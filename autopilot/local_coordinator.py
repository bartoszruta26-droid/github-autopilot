"""Local coordinator reference; never invokes a host or authorizes remote I/O.

Use a dedicated database in a trusted private local directory. Callers must
authenticate and authorize each operation externally. SQLite is not a
distributed lock, and this store does not coordinate with independent WorkStore
instances or GitHub clients.
"""
from bisect import bisect_right
from contextlib import contextmanager
from itertools import groupby
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time

from autopilot.concurrency import session_state_key, validate_session_id
from autopilot.operation_guard import verify_write


class CoordinatorConflict(RuntimeError):
    """The durable identity or claim differs; reconcile before retrying."""


def _authorized(value):
    if type(value) is not bool:
        raise ValueError("Explicit authorization observation required")
    if not value:
        raise PermissionError("Coordinator operation not authorized")


def _digest(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=True,
        separators=(",", ":"), allow_nan=False).encode("ascii")).hexdigest()


def _worker(worker_id):
    validate_session_id(worker_id)
    return _digest("worker-v1", worker_id)


_HEX = re.compile(r"[0-9a-f]+")


def _key(value):
    if (not isinstance(value, str) or len(value) != 64
            or not _HEX.fullmatch(value)):
        raise ValueError("Expected opaque coordinator key")
    return value


def _sha(value):
    if (not isinstance(value, str) or len(value) != 40
            or not _HEX.fullmatch(value)):
        raise ValueError("Expected full observed Git SHA")
    return value


def _revision(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected nonnegative revision")
    return value


def _lease_seconds(value):
    if type(value) is not int or not 1 <= value <= 3600:
        raise ValueError("Expected lease duration of 1–3600 seconds")
    return value


def _fence(value):
    if type(value) is not int or not 1 <= value < 2**63:
        raise ValueError("Expected positive fencing generation")
    return value


def _event_step_valid(previous, current):
    """Validate a retained state change, not only consecutive revisions."""
    if current["revision"] != previous["revision"] + 1:
        return False
    old, new = previous["state"], current["state"]
    kind = current["kind"]
    delta = current["attempts"] - previous["attempts"]
    if current["head"] != previous["head"]:
        return kind == "REPLAN" and old == new == "READY" and delta == 0
    if old == new:
        return kind == "REVISION" and old == "CLAIMED" and delta == 0
    allowed = {("READY","CLAIMED"), ("CLAIMED","VERIFY"),
               ("CLAIMED","QUARANTINED"), ("CLAIMED","READY"),
               ("CLAIMED","BLOCKED"), ("QUARANTINED","READY"),
               ("QUARANTINED","BLOCKED"), ("QUARANTINED","VERIFY"),
               ("VERIFY","DONE")}
    return (kind == "TRANSITION" and (old,new) in allowed
            and delta == (1 if old == "READY" else 0))


def _stored_dependencies(row):
    """Reject malformed persisted edges before interpreting an empty queue."""
    raw = row["dependencies"]
    if raw == "[]":
        return []
    try:
        if not isinstance(raw, str):
            raise ValueError
        deps = json.loads(raw)
        if not isinstance(deps, list):
            raise ValueError
        for dep in deps:
            _key(dep)
        if len(set(deps)) != len(deps):
            raise ValueError
    except (ValueError, RecursionError) as exc:
        raise CoordinatorConflict("Invalid stored dependencies") from exc
    return deps


def _require_scoped_tasks(db, scope, keys):
    """Check deduplicated keys in bounded groups without fetching full tasks."""
    for offset in range(0, len(keys), 128):
        batch = keys[offset:offset+128]
        marks = ",".join("?" for _ in batch)
        count = db.execute(
            "SELECT COUNT(*) FROM tasks WHERE repository=? AND branch=? "
            f"AND key IN ({marks})", (*scope, *batch)).fetchone()[0]
        if count != len(batch):
            raise KeyError("Unknown task in authorized scope")


def _wait_cycles(edges):
    """Return strongly connected cyclic components, using iterative DFS."""
    nodes = set(edges)
    nodes.update(dep for deps in edges.values() for dep in deps)
    graph = {node: sorted(set(edges.get(node, ()))) for node in nodes}
    reverse = {node: [] for node in nodes}
    for node, deps in graph.items():
        for dep in deps:
            reverse[dep].append(node)
    seen, order = set(), []
    for root in sorted(nodes):
        if root in seen:
            continue
        seen.add(root)
        stack = [(root, iter(graph[root]))]
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                order.append(node)
                stack.pop()
            elif child not in seen:
                seen.add(child)
                stack.append((child, iter(graph[child])))
    seen, cycles = set(), []
    for root in reversed(order):
        if root in seen:
            continue
        component, stack = [], [root]
        seen.add(root)
        while stack:
            node = stack.pop()
            component.append(node)
            for child in reverse[node]:
                if child not in seen:
                    seen.add(child)
                    stack.append(child)
        if len(component) > 1 or root in graph[root]:
            cycles.append(sorted(component))
    return sorted(cycles)


class LocalCoordinator:
    """Dedicated, durable SQLite registry with explicit local scope."""

    def __init__(self, path, *, clock_ns=None):
        if clock_ns is not None and not callable(clock_ns):
            raise TypeError("Clock must be callable")
        self._clock_ns = time.time_ns if clock_ns is None else clock_ns
        path = Path(path)
        if path.is_symlink() or not path.parent.is_dir():
            raise ValueError("Expected a dedicated database in a private directory")
        self.path = path.resolve()
        parent = self.path.parent.stat()
        if parent.st_uid != os.geteuid() or parent.st_mode & 0o077:
            raise ValueError("Coordinator directory must be owner-only")
        if not hasattr(os, "O_NOFOLLOW"):
            raise RuntimeError("Safe local database setup unavailable")
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY |
                         os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        self._file_identity = None
        self._file_identity = self._check_file()
        with self._transaction() as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master "
                      "WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
            if tables and "coordinator_meta" not in tables:
                raise CoordinatorConflict("Database belongs to another application")
            db.execute("CREATE TABLE IF NOT EXISTS coordinator_meta "
                       "(name TEXT PRIMARY KEY, version INTEGER NOT NULL)")
            if not tables:
                db.execute("INSERT INTO coordinator_meta VALUES ('local-v1', 1)")
            if db.execute("SELECT 1 FROM coordinator_meta WHERE name='local-v1'").fetchone() is None:
                raise CoordinatorConflict("Coordinator identity marker missing")
            if db.execute("SELECT version FROM coordinator_meta WHERE name='local-v1'").fetchone()[0] != 1:
                raise ValueError("Unsupported coordinator schema")
            db.execute("CREATE TABLE IF NOT EXISTS sessions "
                       "(key TEXT PRIMARY KEY, repository TEXT NOT NULL, "
                       "branch TEXT NOT NULL, worker TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS tasks "
                       "(key TEXT PRIMARY KEY, operation TEXT NOT NULL UNIQUE, "
                       "repository TEXT NOT NULL, branch TEXT NOT NULL, "
                       "head TEXT NOT NULL, dependencies TEXT NOT NULL, "
                       "state TEXT NOT NULL, revision INTEGER NOT NULL, "
                       "attempts INTEGER NOT NULL, owner TEXT REFERENCES sessions(key))")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_branch_claim "
                       "ON tasks(repository,branch) "
                       "WHERE state IN ('CLAIMED','VERIFY','QUARANTINED')")
            db.execute("CREATE TABLE IF NOT EXISTS task_results "
                       "(task TEXT PRIMARY KEY REFERENCES tasks(key), "
                       "result_head TEXT NOT NULL, evidence TEXT, verifier TEXT REFERENCES sessions(key))")
            db.execute("CREATE TABLE IF NOT EXISTS recovery_receipts "
                       "(task TEXT REFERENCES tasks(key), attempt INTEGER NOT NULL, "
                       "evidence TEXT NOT NULL, verifier TEXT NOT NULL REFERENCES sessions(key), "
                       "PRIMARY KEY(task,attempt))")
            lease_version = db.execute("SELECT version FROM coordinator_meta WHERE name='leases-v1'").fetchone()
            lease_tables = {"coordinator_clock","branch_fences","task_leases"}
            if lease_version is not None and (lease_version[0] != 1 or not lease_tables <= tables):
                raise CoordinatorConflict("Lease schema missing or unsupported")
            if lease_version is None and tables & lease_tables and not lease_tables <= tables:
                raise CoordinatorConflict("Incomplete legacy lease schema")
            db.execute("CREATE TABLE IF NOT EXISTS coordinator_clock "
                       "(singleton INTEGER PRIMARY KEY CHECK(singleton=1), last_ns INTEGER NOT NULL)")
            if "coordinator_clock" not in tables:
                db.execute("INSERT INTO coordinator_clock VALUES (1,0)")
            if db.execute("SELECT 1 FROM coordinator_clock WHERE singleton=1").fetchone() is None:
                raise CoordinatorConflict("Coordinator clock watermark missing")
            db.execute("CREATE TABLE IF NOT EXISTS branch_fences "
                       "(repository TEXT NOT NULL, branch TEXT NOT NULL, "
                       "generation INTEGER NOT NULL, PRIMARY KEY(repository,branch))")
            db.execute("CREATE TABLE IF NOT EXISTS task_leases "
                       "(task TEXT PRIMARY KEY REFERENCES tasks(key), "
                       "attempt INTEGER NOT NULL, generation INTEGER NOT NULL, "
                       "issued_ns INTEGER NOT NULL, heartbeat_ns INTEGER NOT NULL, "
                       "expires_ns INTEGER NOT NULL)")
            if lease_version is None:
                db.execute("INSERT INTO coordinator_meta VALUES ('leases-v1',1)")
            db.execute("CREATE TABLE IF NOT EXISTS admission_windows "
                       "(key TEXT PRIMARY KEY, repository TEXT NOT NULL, branch TEXT NOT NULL, "
                       "opened_ns INTEGER NOT NULL, deadline_ns INTEGER NOT NULL, "
                       "start_limit INTEGER NOT NULL, starts INTEGER NOT NULL, reserve_seconds INTEGER NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS admission_scope ON admission_windows(repository,branch,opened_ns)")
            db.execute("CREATE TABLE IF NOT EXISTS admission_charges "
                       "(window TEXT NOT NULL REFERENCES admission_windows(key), "
                       "task TEXT NOT NULL REFERENCES tasks(key), attempt INTEGER NOT NULL, "
                       "estimate_seconds INTEGER NOT NULL, charged_ns INTEGER NOT NULL, "
                       "PRIMARY KEY(task,attempt))")
            db.execute("CREATE TABLE IF NOT EXISTS task_replans "
                       "(task TEXT REFERENCES tasks(key), revision INTEGER NOT NULL, "
                       "old_head TEXT NOT NULL, new_head TEXT NOT NULL, "
                       "evidence TEXT NOT NULL, actor TEXT REFERENCES sessions(key), "
                       "PRIMARY KEY(task,revision))")
            had_events = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='task_events'").fetchone() is not None
            event_version = db.execute("SELECT version FROM coordinator_meta WHERE name='events-v1'").fetchone()
            if event_version is not None and (event_version[0] != 1 or not had_events):
                raise CoordinatorConflict("Event ledger missing or unsupported")
            db.execute("CREATE TABLE IF NOT EXISTS task_events "
                       "(seq INTEGER PRIMARY KEY AUTOINCREMENT, task TEXT NOT NULL REFERENCES tasks(key), "
                       "revision INTEGER NOT NULL, state TEXT NOT NULL, attempts INTEGER NOT NULL, "
                       "head TEXT NOT NULL, kind TEXT NOT NULL, UNIQUE(task,revision))")
            # Keep branch-local work proportional to the selected scope.
            # The task index retains rowid order for FIFO within a branch.
            db.execute("CREATE INDEX IF NOT EXISTS task_scope ON tasks(repository,branch)")
            db.execute("CREATE INDEX IF NOT EXISTS session_scope ON sessions(repository,branch)")
            db.execute("CREATE INDEX IF NOT EXISTS event_task_seq ON task_events(task,seq)")
            db.execute("CREATE INDEX IF NOT EXISTS charge_window ON admission_charges(window)")
            # Only a genuinely pre-ledger database receives a baseline.
            # Missing history in an already initialized ledger is not repaired.
            if event_version is None:
                if not had_events:
                    db.execute("INSERT INTO task_events(task,revision,state,attempts,head,kind) "
                               "SELECT key,revision,state,attempts,head,'BASELINE' FROM tasks")
                db.execute("INSERT INTO coordinator_meta VALUES ('events-v1',1)")
            db.execute("CREATE TRIGGER IF NOT EXISTS task_event_insert AFTER INSERT ON tasks "
                       "BEGIN INSERT INTO task_events(task,revision,state,attempts,head,kind) "
                       "VALUES (NEW.key,NEW.revision,NEW.state,NEW.attempts,NEW.head,'REGISTER'); END")
            db.execute("CREATE TRIGGER IF NOT EXISTS task_event_update AFTER UPDATE ON tasks "
                       "WHEN NEW.revision != OLD.revision BEGIN "
                       "INSERT INTO task_events(task,revision,state,attempts,head,kind) "
                       "VALUES (NEW.key,NEW.revision,NEW.state,NEW.attempts,NEW.head,"
                       "CASE WHEN NEW.head != OLD.head THEN 'REPLAN' "
                       "WHEN NEW.state != OLD.state THEN 'TRANSITION' ELSE 'REVISION' END); END")

    def _check_file(self):
        parent = self.path.parent.stat()
        if parent.st_uid != os.geteuid() or parent.st_mode & 0o077:
            raise ValueError("Coordinator directory must remain owner-only")
        info = self.path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_nlink != 1 or info.st_mode & 0o077):
            raise ValueError("Coordinator database must be an owner-only regular file")
        identity = (info.st_dev, info.st_ino)
        if self._file_identity is not None and identity != self._file_identity:
            raise CoordinatorConflict("Coordinator database identity changed")
        return identity

    @contextmanager
    def _transaction(self, *, read_only=False):
        self._check_file()
        db = sqlite3.connect(str(self.path), timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            if read_only:
                db.execute("PRAGMA query_only=ON")
                db.execute("BEGIN")
            else:
                db.execute("BEGIN IMMEDIATE")
            self._check_file()
            yield db
            self._check_file()
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _now(self, db):
        """Read the coordinator clock inside the transaction; reject rollback."""
        now = self._clock_ns()
        if type(now) is not int or not 0 < now < 2**63 - 3600*10**9:
            raise ValueError("Invalid coordinator clock")
        watermark = db.execute("SELECT last_ns FROM coordinator_clock WHERE singleton=1").fetchone()
        if watermark is None:
            raise CoordinatorConflict("Coordinator clock watermark missing")
        last = watermark[0]
        if type(last) is not int or last < 0:
            raise CoordinatorConflict("Invalid persisted clock watermark")
        if now < last:
            raise CoordinatorConflict("Coordinator clock regressed")
        db.execute("UPDATE coordinator_clock SET last_ns=? WHERE singleton=1", (now,))
        return now

    @staticmethod
    def _lease(db, task_key):
        row = db.execute("SELECT * FROM task_leases WHERE task=?", (task_key,)).fetchone()
        if row is None:
            return None
        try:
            _fence(row["generation"])
        except ValueError as exc:
            raise CoordinatorConflict("Invalid persisted lease generation") from exc
        if (type(row["attempt"]) is not int or not 1 <= row["attempt"] <= 3
                or any(type(row[k]) is not int for k in ("issued_ns","heartbeat_ns","expires_ns"))
                or not 0 < row["issued_ns"] <= row["heartbeat_ns"] < row["expires_ns"]
                or row["expires_ns"] > row["issued_ns"]+3600*10**9):
            raise CoordinatorConflict("Invalid persisted lease")
        return {"generation": row["generation"], "attempt": row["attempt"],
                "issuedNs": row["issued_ns"], "heartbeatNs": row["heartbeat_ns"],
                "expiresNs": row["expires_ns"]}

    def _issue_lease(self, db, row, seconds):
        now = self._now(db)
        resource = (row["repository"], row["branch"])
        old = db.execute("SELECT generation FROM branch_fences WHERE repository=? AND branch=?",
                         resource).fetchone()
        historical = db.execute("SELECT MAX(l.generation) FROM task_leases l "
                                "JOIN tasks t ON l.task=t.key WHERE t.repository=? AND t.branch=?",
                                resource).fetchone()[0]
        if historical is not None and (old is None or old[0] < historical):
            raise CoordinatorConflict("Branch fencing history regressed")
        generation = 1 if old is None else _fence(_fence(old[0])+1)
        db.execute("INSERT INTO branch_fences VALUES (?,?,?) "
                   "ON CONFLICT(repository,branch) DO UPDATE SET generation=excluded.generation",
                   (*resource, generation))
        cap = db.execute("SELECT w.deadline_ns-w.reserve_seconds*1000000000 "
                         "FROM admission_charges a JOIN admission_windows w ON a.window=w.key "
                         "WHERE a.task=? AND a.attempt=?", (row["key"],row["attempts"]+1)).fetchone()
        expires = now+seconds*10**9
        if cap is not None:
            expires = min(expires, cap[0])
            if expires <= now:
                raise CoordinatorConflict("Admission deadline elapsed before lease issue")
        db.execute("INSERT INTO task_leases VALUES (?,?,?,?,?,?) "
                   "ON CONFLICT(task) DO UPDATE SET attempt=excluded.attempt, "
                   "generation=excluded.generation, issued_ns=excluded.issued_ns, "
                   "heartbeat_ns=excluded.heartbeat_ns, expires_ns=excluded.expires_ns",
                   (row["key"], row["attempts"]+1, generation, now, now, expires))
        return self._lease(db, row["key"])

    @staticmethod
    def _session(db, session_key, worker_id):
        row = db.execute("SELECT * FROM sessions WHERE key=?",
                         (_key(session_key),)).fetchone()
        if row is None:
            raise KeyError("Unknown session")
        if row["worker"] != _worker(worker_id):
            raise PermissionError("Session worker mismatch")
        return row

    def register_session(self, *, repository, branch, session_id, worker_id, authorized):
        """Idempotently register an immutable, scoped logical session."""
        _authorized(authorized)
        key = session_state_key(repository, branch, session_id)
        worker = _worker(worker_id)
        with self._transaction() as db:
            row = db.execute("SELECT * FROM sessions WHERE key=?", (key,)).fetchone()
            if row is None:
                db.execute("INSERT INTO sessions VALUES (?,?,?,?)",
                           (key, repository.lower(), branch, worker))
            elif (row["repository"], row["branch"], row["worker"]) != (
                    repository.lower(), branch, worker):
                raise CoordinatorConflict("Session already bound to another worker")
        return key

    def session(self, session_key, *, worker_id, authorized):
        """Return only the authorized session's scope, not raw worker identity."""
        _authorized(authorized)
        with self._transaction(read_only=True) as db:
            row = self._session(db, session_key, worker_id)
            return {"sessionKey": row["key"], "repository": row["repository"],
                    "branch": row["branch"]}

    @staticmethod
    def _task(db, task_key, session):
        row = db.execute("SELECT * FROM tasks WHERE key=?", (_key(task_key),)).fetchone()
        if row is None or (row["repository"], row["branch"]) != (
                session["repository"], session["branch"]):
            raise KeyError("Unknown task in authorized scope")
        return row

    @staticmethod
    def _view(row):
        try:
            dependencies = _stored_dependencies(row)
        except CoordinatorConflict:
            # An unreadable edge must not roll back expiry or quarantine.
            if row["state"] != "QUARANTINED":
                raise
            dependencies = None
        return {"taskKey": row["key"], "repository": row["repository"],
                "branch": row["branch"], "head": row["head"],
                "dependencies": dependencies,
                "state": row["state"], "revision": row["revision"],
                "attempts": row["attempts"], "owner": row["owner"]}

    def register_task(self, session_key, *, worker_id, task_id, operation_key,
                      head, dependencies=(), authorized):
        """Register a canonical task in the session scope, without claiming it."""
        _authorized(authorized)
        validate_session_id(task_id)
        validate_session_id(operation_key)
        _sha(head)
        if not isinstance(dependencies, (list, tuple)):
            raise ValueError("Expected explicit dependency keys")
        deps = sorted(_key(x) for x in dependencies)
        if len(set(deps)) != len(deps):
            raise ValueError("Duplicate dependency")
        encoded = json.dumps(deps, separators=(",", ":"))
        operation = _digest("operation-v1", operation_key)
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            repo, branch = session["repository"], session["branch"]
            key = _digest("task-v1", repo, branch, task_id)
            if key in deps:
                raise ValueError("Task cannot depend on itself")
            _require_scoped_tasks(db, (repo, branch), deps)
            prior = db.execute("SELECT * FROM tasks WHERE key=? OR operation=?",
                               (key, operation)).fetchall()
            if prior:
                if len(prior) != 1 or tuple(prior[0][k] for k in (
                        "key", "operation", "repository", "branch", "head", "dependencies")) != (
                        key, operation, repo, branch, head, encoded):
                    raise CoordinatorConflict("Task or operation identity already bound")
                return self._view(prior[0])
            db.execute("INSERT INTO tasks VALUES (?,?,?,?,?,?,'READY',0,0,NULL)",
                       (key, operation, repo, branch, head, encoded))
            return self._view(self._task(db, key, session))

    def task(self, session_key, task_key, *, worker_id, authorized):
        """Read a task in the authenticated caller's repository/ref scope."""
        _authorized(authorized)
        with self._transaction(read_only=True) as db:
            session = self._session(db, session_key, worker_id)
            row = self._task(db, task_key, session)
            return {**self._view(row), "lease": self._lease(db, row["key"])}

    @staticmethod
    def _verified_keys(db, scope, keys):
        """Verify scoped receipts in bounded batches in the current snapshot."""
        verified = set()
        keys = list(dict.fromkeys(keys))
        for start in range(0, len(keys), 128):
            batch = keys[start:start+128]
            marks = ",".join("?" for _ in batch)
            receipts = db.execute(
                "SELECT t.key,t.revision,t.head,t.state,t.attempts,r.result_head,r.evidence,"
                "o.worker AS producer,v.worker AS reviewer FROM tasks t "
                "JOIN task_results r ON r.task=t.key "
                "JOIN sessions o ON o.key=t.owner AND o.repository=t.repository AND o.branch=t.branch "
                "JOIN sessions v ON v.key=r.verifier AND v.repository=t.repository AND v.branch=t.branch "
                "WHERE t.repository=? AND t.branch=? AND t.state='DONE' "
                "AND o.worker<>v.worker AND r.result_head<>t.head "
                f"AND t.key IN ({marks})", (*scope, *batch))
            valid = {}
            for task in receipts:
                try:
                    _sha(task["result_head"])
                    for name in ("producer", "reviewer", "evidence"):
                        _key(task[name])
                except ValueError:
                    continue
                valid[task["key"]] = task
            if not valid:
                continue
            marks = ",".join("?" for _ in valid)
            events = db.execute(
                f"SELECT * FROM task_events WHERE task IN ({marks}) ORDER BY task,seq",
                tuple(valid))
            for key, history in groupby(events, key=lambda event: event["task"]):
                if LocalCoordinator._audit_rows(valid[key], list(history))["consistent"]:
                    verified.add(key)
        return verified

    def claim(self, session_key, task_key, *, worker_id, expected_revision,
              observed_head, authorized, lease_seconds=300, window_key=None,
              estimated_seconds=None):
        """Atomically reserve one task and branch; no external effect is invoked."""
        _authorized(authorized)
        _revision(expected_revision)
        _sha(observed_head)
        _lease_seconds(lease_seconds)
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            row = self._task(db, task_key, session)
            if (row["revision"] != expected_revision or row["state"] != "READY"
                    or row["head"] != observed_head or row["attempts"] >= 3):
                raise CoordinatorConflict("Task revision, state, HEAD or attempt limit changed")
            deps = _stored_dependencies(row)
            scope = (row["repository"], row["branch"])
            if deps and len(self._verified_keys(db, scope, deps)) != len(deps):
                raise CoordinatorConflict("Dependency not verified")
            occupied = db.execute("SELECT key FROM tasks WHERE repository=? AND branch=? "
                "AND state IN ('CLAIMED','VERIFY','QUARANTINED')",
                (row["repository"], row["branch"])).fetchone()
            if occupied is not None:
                raise CoordinatorConflict("Branch already reserved")
            self._charge_admission(db, row, window_key, estimated_seconds)
            changed = db.execute("UPDATE tasks SET state='CLAIMED', owner=?, "
                "revision=revision+1, attempts=attempts+1 WHERE key=? AND revision=?",
                (session["key"], row["key"], expected_revision))
            if changed.rowcount != 1:
                raise CoordinatorConflict("Task revision changed")
            lease = self._issue_lease(db, row, lease_seconds)
            return {**self._view(self._checked_checkpoint(db, task_key, session)), "lease": lease}

    @staticmethod
    def _require_owner(row, session, revision, states):
        if row["revision"] != revision or row["state"] not in states:
            raise CoordinatorConflict("Task state or revision changed")
        if row["owner"] != session["key"]:
            raise PermissionError("Claim belongs to another session")

    @staticmethod
    def _require_verifier(db, row, session, revision, states):
        if row["revision"] != revision or row["state"] not in states:
            raise CoordinatorConflict("Task state or revision changed")
        owner = db.execute("SELECT worker,repository,branch FROM sessions WHERE key=?",
                           (row["owner"],)).fetchone()
        if (owner is None or (owner["repository"], owner["branch"]) !=
                (row["repository"], row["branch"])):
            raise CoordinatorConflict("Stored claim owner scope mismatch")
        if owner["worker"] == session["worker"]:
            raise PermissionError("Independent verifier required")

    def submit_result(self, session_key, task_key, *, worker_id,
                      expected_revision, generation, result_head, authorized):
        """Record a live owner result, or quarantine if its lease has expired."""
        _authorized(authorized)
        _revision(expected_revision)
        _sha(result_head)
        _fence(generation)
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            row = self._task(db, task_key, session)
            self._require_owner(row, session, expected_revision, ("CLAIMED",))
            lease = self._assert_fence(db, row, generation)
            now = self._now(db)
            if now >= lease["expiresNs"]:
                self._expire(db, row)
                return self._view(self._task(db, task_key, session))
            self._live_lease_cap(db, row, lease, now)
            if result_head == row["head"]:
                raise CoordinatorConflict("No new commit; reconcile rather than report success")
            db.execute("INSERT INTO task_results VALUES (?,?,NULL,NULL)",
                       (row["key"], result_head))
            db.execute("UPDATE tasks SET state='VERIFY', revision=revision+1 WHERE key=?",
                       (row["key"],))
            return self._view(self._checked_checkpoint(db, task_key, session))

    def verify_result(self, session_key, task_key, *, worker_id,
                      expected_revision, observed_commit, observed_head,
                      content_match, diff_in_scope, ci_head, ci_status,
                      executor_stopped, evidence_id, authorized, authenticated):
        """Record independent evidence; aggregate CI status is supplied by caller.

        The trusted verifier must establish all required workflows and job
        provenance before supplying success. The local store cannot authenticate
        host evidence or enforce a remote mutation target.
        """
        _authorized(authorized)
        _authorized(authenticated)
        _revision(expected_revision)
        _sha(observed_head)
        validate_session_id(evidence_id)
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            row = self._task(db, task_key, session)
            self._require_verifier(db, row, session, expected_revision, ("VERIFY",))
            if type(executor_stopped) is not bool:
                raise ValueError("Explicit executor-stop observation required")
            if not executor_stopped:
                raise CoordinatorConflict("Prior executor has not been confirmed stopped")
            result = db.execute("SELECT result_head,evidence,verifier FROM task_results WHERE task=?",
                                (row["key"],)).fetchone()
            if result is None:
                raise CoordinatorConflict("Result not recorded")
            if result["evidence"] is not None or result["verifier"] is not None:
                raise CoordinatorConflict("Pending result already contains verification evidence")
            sha = result["result_head"]
            _sha(sha)
            if sha == row["head"]:
                raise CoordinatorConflict("Result does not change pinned HEAD")
            if db.execute("SELECT 1 FROM task_results r JOIN tasks t ON r.task=t.key "
                          "WHERE t.repository=? AND t.branch=? AND t.state='DONE' "
                          "AND r.result_head=? AND t.key<>?",
                          (row["repository"], row["branch"], sha, row["key"])).fetchone():
                raise CoordinatorConflict("Commit already credited in this branch")
            verdict = verify_write(commit_sha=sha, observed_commit=observed_commit,
                content_match=content_match, diff_in_scope=diff_in_scope,
                tests_required=True, ci_head=ci_head, ci_status=ci_status)
            if not verdict["verified"] or observed_head != sha:
                raise CoordinatorConflict("Result or required CI not independently verified")
            receipt = _digest("verification-v1", evidence_id)
            if db.execute("SELECT 1 FROM task_results WHERE evidence=?", (receipt,)).fetchone():
                raise CoordinatorConflict("Verification evidence already consumed")
            db.execute("UPDATE task_results SET evidence=?, verifier=? WHERE task=?",
                       (receipt, session["key"], row["key"]))
            db.execute("UPDATE tasks SET state='DONE', revision=revision+1 WHERE key=?",
                       (row["key"],))
            return self._view(self._checked_checkpoint(db, task_key, session))

    def quarantine(self, session_key, task_key, *, worker_id,
                   expected_revision, authorized):
        """Preserve ownership and branch exclusion when an effect is unknown."""
        _authorized(authorized)
        _revision(expected_revision)
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            row = self._task(db, task_key, session)
            self._require_owner(row, session, expected_revision, ("CLAIMED",))
            db.execute("UPDATE tasks SET state='QUARANTINED', revision=revision+1 WHERE key=?",
                       (row["key"],))
            return self._view(self._task(db, task_key, session))

    def reconcile_absence(self, session_key, task_key, *, worker_id,
                          expected_revision, observed_head, effect_absent,
                          executor_stopped, evidence_id, authorized, authenticated):
        """Release only after independent, authoritative absence of all effects.

        A matching HEAD alone cannot prove absence. A trusted verifier must
        establish that the previous executor cannot still mutate the target.
        """
        _authorized(authorized)
        _authorized(authenticated)
        _revision(expected_revision)
        _sha(observed_head)
        validate_session_id(evidence_id)
        if type(effect_absent) is not bool or type(executor_stopped) is not bool:
            raise ValueError("Explicit absence and executor-stop observations required")
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            row = self._task(db, task_key, session)
            self._require_verifier(db, row, session, expected_revision, ("CLAIMED", "QUARANTINED"))
            if not effect_absent or not executor_stopped or observed_head != row["head"]:
                raise CoordinatorConflict("Effect absence or original HEAD unconfirmed")
            receipt = _digest("recovery-v2", evidence_id)
            if db.execute("SELECT 1 FROM recovery_receipts WHERE evidence IN (?,?,?)",
                          (receipt, _digest("absence-v1", evidence_id),
                           _digest("present-v1", evidence_id))).fetchone():
                raise CoordinatorConflict("Recovery evidence already consumed")
            db.execute("INSERT INTO recovery_receipts VALUES (?,?,?,?)",
                       (row["key"], row["attempts"], receipt, session["key"]))
            state = "BLOCKED" if row["attempts"] >= 3 else "READY"
            db.execute("UPDATE tasks SET state=?, owner=NULL, revision=revision+1 WHERE key=?",
                       (state, row["key"]))
            return self._view(self._checked_checkpoint(db, task_key, session))

    @staticmethod
    def _assert_fence(db, row, generation):
        _fence(generation)
        lease = LocalCoordinator._lease(db, row["key"])
        latest = db.execute("SELECT generation FROM branch_fences WHERE repository=? AND branch=?",
                            (row["repository"], row["branch"])).fetchone()
        if (lease is None or latest is None or lease["attempt"] != row["attempts"]
                or lease["generation"] != generation or latest[0] != generation):
            raise CoordinatorConflict("Stale or missing fencing generation")
        return lease

    def _live_lease_cap(self, db, row, lease, now):
        """Recheck the original admission before accepting live worker activity.

        Expiry and independent recovery stay available even when the ledger
        cannot substantiate a live renewal.
        """
        if now < lease["heartbeatNs"]:
            raise CoordinatorConflict("Lease heartbeat is in the future")
        window = self._active_admission(db, row)
        charge = db.execute("SELECT window, charged_ns FROM admission_charges "
                            "WHERE task=? AND attempt=?",
                            (row["key"], lease["attempt"])).fetchone()
        if window is None:
            if charge is not None:
                raise CoordinatorConflict("Missing lease admission window")
            return None
        if charge is None or charge["window"] != window["key"]:
            raise CoordinatorConflict("Missing or stale lease charge")
        self._admission_view(window, now)
        self._check_admission_charges(db, window)
        if charge["charged_ns"] > lease["issuedNs"]:
            raise CoordinatorConflict("Lease issued before admission")
        cap = window["deadline_ns"] - window["reserve_seconds"] * 10**9
        if lease["expiresNs"] > cap:
            raise CoordinatorConflict("Lease exceeds admission deadline")
        return cap

    @staticmethod
    def _expire(db, row):
        db.execute("UPDATE tasks SET state='QUARANTINED', revision=revision+1 WHERE key=?",
                   (row["key"],))

    def heartbeat(self, session_key, task_key, *, worker_id, expected_revision,
                  generation, lease_seconds, authorized):
        """Renew a live claim in one transaction; expiry retains branch exclusion.

        A heartbeat increments revision, not attempts or fencing generation.
        A claim cannot be prolonged past one hour after its original issue.
        """
        _authorized(authorized)
        _revision(expected_revision)
        _lease_seconds(lease_seconds)
        _fence(generation)
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            row = self._task(db, task_key, session)
            self._require_owner(row, session, expected_revision, ("CLAIMED",))
            lease = self._assert_fence(db, row, generation)
            now = self._now(db)
            if now >= lease["expiresNs"]:
                self._expire(db, row)
            else:
                deadline = min(lease["issuedNs"]+3600*10**9,
                               max(lease["expiresNs"], now+lease_seconds*10**9))
                cap = self._live_lease_cap(db, row, lease, now)
                if cap is not None:
                    deadline = min(deadline, cap)
                db.execute("UPDATE task_leases SET heartbeat_ns=?, expires_ns=? WHERE task=?",
                           (now, deadline, row["key"]))
                db.execute("UPDATE tasks SET revision=revision+1 WHERE key=?", (row["key"],))
                self._checked_checkpoint(db, task_key, session)
            return {**self._view(self._task(db, task_key, session)),
                    "lease": self._lease(db, row["key"])}

    def inspect_claim(self, session_key, task_key, *, worker_id,
                      expected_revision, authorized):
        """Explicit scoped observation, not a timer or background reaper.

        Expired or legacy claims without lease evidence become quarantined;
        they are never returned directly to READY or given a new generation.
        """
        _authorized(authorized)
        _revision(expected_revision)
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            row = self._task(db, task_key, session)
            if row["revision"] != expected_revision:
                raise CoordinatorConflict("Task revision changed")
            lease = self._lease(db, row["key"])
            now = self._now(db)
            if row["state"] == "CLAIMED":
                if lease is None or now >= lease["expiresNs"]:
                    self._expire(db, row)
                else:
                    self._assert_fence(db, row, lease["generation"])
                    self._live_lease_cap(db, row, lease, now)
            return {**self._view(self._task(db, task_key, session)),
                    "lease": lease, "observedNs": now}

    def check_fence(self, session_key, task_key, *, worker_id, expected_revision,
                    generation, observed_head, authorized):
        """Check local authority now; never grant or perform a remote write.

        The target must still enforce fencing/CAS atomically with its mutation.
        A successful check alone cannot eliminate a check-to-write race.
        """
        _authorized(authorized)
        _revision(expected_revision)
        _fence(generation)
        _sha(observed_head)
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            row = self._task(db, task_key, session)
            self._require_owner(row, session, expected_revision, ("CLAIMED",))
            lease = self._assert_fence(db, row, generation)
            now = self._now(db)
            if now >= lease["expiresNs"]:
                self._expire(db, row)
                return {"allowedLocally": False, "reason": "LEASE_EXPIRED",
                        "revision": expected_revision+1}
            self._live_lease_cap(db, row, lease, now)
            return {"allowedLocally": observed_head == row["head"],
                    "reason": "LOCAL_CHECK_ONLY" if observed_head == row["head"] else "HEAD_CHANGED",
                    "revision": expected_revision}

    def reconcile_present(self, session_key, task_key, *, worker_id,
                          expected_revision, observed_commit, observed_head,
                          executor_stopped, evidence_id, authorized, authenticated):
        """Independently adopt a late commit into VERIFY, never directly DONE."""
        _authorized(authorized)
        _authorized(authenticated)
        _revision(expected_revision)
        _sha(observed_commit)
        _sha(observed_head)
        validate_session_id(evidence_id)
        if type(executor_stopped) is not bool:
            raise ValueError("Explicit executor-stop observation required")
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            row = self._task(db, task_key, session)
            self._require_verifier(db, row, session, expected_revision, ("QUARANTINED",))
            if (not executor_stopped or observed_commit != observed_head
                    or observed_commit == row["head"]):
                raise CoordinatorConflict("Late effect or stopped executor not established")
            db.execute("INSERT INTO task_results VALUES (?,?,NULL,NULL)",
                       (row["key"], observed_commit))
            receipt = _digest("recovery-v2", evidence_id)
            if db.execute("SELECT 1 FROM recovery_receipts WHERE evidence IN (?,?,?)",
                          (receipt, _digest("absence-v1", evidence_id),
                           _digest("present-v1", evidence_id))).fetchone():
                raise CoordinatorConflict("Recovery evidence already consumed")
            db.execute("INSERT INTO recovery_receipts VALUES (?,?,?,?)",
                       (row["key"], row["attempts"], receipt, session["key"]))
            db.execute("UPDATE tasks SET state='VERIFY', revision=revision+1 WHERE key=?",
                       (row["key"],))
            return self._view(self._task(db, task_key, session))

    def replan_ready(self, session_key, task_key, *, worker_id,
                     expected_revision, expected_head, observed_head,
                     evidence_id, authorized, authenticated):
        """Rebind only unclaimed READY work after independently observed HEAD.

        Existing operation identity, attempts and dependencies remain immutable.
        The caller verifies the diff and continued suitability of the plan.
        """
        _authorized(authorized)
        _authorized(authenticated)
        _revision(expected_revision)
        _sha(expected_head)
        _sha(observed_head)
        validate_session_id(evidence_id)
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            row = self._task(db, task_key, session)
            if (row["state"] != "READY" or row["owner"] is not None
                    or row["revision"] != expected_revision or row["head"] != expected_head
                    or row["attempts"] >= 3 or expected_head == observed_head):
                raise CoordinatorConflict("Replan requires fresh unclaimed READY work")
            if db.execute("SELECT 1 FROM tasks WHERE repository=? AND branch=? "
                          "AND state IN ('CLAIMED','VERIFY','QUARANTINED')",
                          (row["repository"], row["branch"])).fetchone():
                raise CoordinatorConflict("Branch has an unresolved claim")
            receipt = _digest("replan-v1", evidence_id)
            if db.execute("SELECT 1 FROM task_replans WHERE evidence=?", (receipt,)).fetchone():
                raise CoordinatorConflict("Replan evidence already consumed")
            db.execute("INSERT INTO task_replans VALUES (?,?,?,?,?,?)",
                       (row["key"], expected_revision+1, expected_head, observed_head,
                        receipt, session["key"]))
            db.execute("UPDATE tasks SET head=?, revision=revision+1 WHERE key=?",
                       (observed_head, row["key"]))
            return self._view(self._checked_checkpoint(db, task_key, session))

    def wait_graph(self, session_key, *, worker_id, authorized):
        """Scoped wait graph of existing tasks; diagnostic only, never cancels."""
        _authorized(authorized)
        with self._transaction(read_only=True) as db:
            session = self._session(db, session_key, worker_id)
            rows = db.execute("SELECT * FROM tasks WHERE repository=? AND branch=? ORDER BY key",
                              (session["repository"], session["branch"])).fetchall()
            by_key = {row["key"]: row for row in rows}
            occupied = next((row["key"] for row in rows
                             if row["state"] in ("CLAIMED", "VERIFY", "QUARANTINED")), None)
            edges = {}
            ready = {row["key"]: _stored_dependencies(row) for row in rows
                     if row["state"] == "READY"}
            needed = {dep for deps in ready.values() for dep in deps}
            if not needed <= by_key.keys():
                raise CoordinatorConflict("Missing dependency in stored graph")
            scope = (session["repository"], session["branch"])
            verified = self._verified_keys(db, scope, needed) if needed else set()
            for key, deps in ready.items():
                waits = set(deps) - verified
                if occupied is not None:
                    waits.add(occupied)
                edges[key] = sorted(waits)
            return {"edges": edges, "occupiedBy": occupied,
                    "cycles": _wait_cycles(edges)}

    def replan_history(self, session_key, task_key, *, worker_id, authorized):
        """Read retained plan revisions without exposing raw receipt or actor IDs."""
        _authorized(authorized)
        with self._transaction(read_only=True) as db:
            session = self._session(db, session_key, worker_id)
            row = self._task(db, task_key, session)
            return [dict(revision=r["revision"], oldHead=r["old_head"],
                         newHead=r["new_head"], evidenceDigest=r["evidence"])
                    for r in db.execute("SELECT * FROM task_replans WHERE task=? ORDER BY revision",
                                        (row["key"],))]

    @staticmethod
    def _page_bounds(after, limit):
        _revision(after)
        if after >= 2**63:
            raise ValueError("Event cursor exceeds SQLite sequence range")
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError("Expected event page size 1–500")

    @staticmethod
    def _event_page(db, scope, after, limit, through):
        rows = db.execute("SELECT e.* FROM task_events e JOIN tasks t ON e.task=t.key "
                          "WHERE t.repository=? AND t.branch=? AND e.seq>? AND e.seq<=? "
                          "ORDER BY e.seq LIMIT ?",
                          (*scope, after, through, limit+1)).fetchall()
        page = [dict(sequence=x["seq"], taskKey=x["task"], revision=x["revision"],
                     state=x["state"], attempts=x["attempts"], head=x["head"], kind=x["kind"])
                for x in rows[:limit]]
        return {"events": page, "nextAfter": page[-1]["sequence"] if page else after,
                "hasMore": len(rows)>limit}

    def events(self, session_key, *, worker_id, authorized, after=0, limit=100):
        """Return a live ordered event page for exactly one repository/ref."""
        _authorized(authorized)
        self._page_bounds(after, limit)
        with self._transaction(read_only=True) as db:
            session = self._session(db, session_key, worker_id)
            scope = (session["repository"], session["branch"])
            return self._event_page(db, scope, after, limit, 2**63-1)

    def event_batch(self, session_key, *, worker_id, authorized, after=0, limit=100,
                    cursor=None):
        """Drain a finite append-only event range across restarts.

        Pass nextCursor unchanged to resume. After the last page use nextAfter
        as the starting point of a new batch. Checkpoints detect accidental
        scope changes and missing rows, not malicious edits or replacement.
        A checkpoint grants no access. Each page rechecks the caller.
        """
        _authorized(authorized)
        self._page_bounds(after, limit)
        with self._transaction(read_only=True) as db:
            session = self._session(db, session_key, worker_id)
            scope = (session["repository"], session["branch"])
            scope_id = _digest("event-batch-v1", *scope)
            if cursor is None:
                through, remaining = db.execute(
                    "SELECT MAX(e.seq), COUNT(*) FROM task_events e JOIN tasks t ON e.task=t.key "
                    "WHERE t.repository=? AND t.branch=? AND e.seq>?", (*scope, after)).fetchone()
                if through is None:
                    through = after
            else:
                if (after or type(cursor) is not dict
                        or set(cursor) != {"scope", "after", "through", "remaining"}):
                    raise ValueError("Expected one event batch cursor")
                if cursor["scope"] != scope_id:
                    raise CoordinatorConflict("Event cursor scope changed")
                after, through, remaining = (cursor[k] for k in ("after", "through", "remaining"))
                self._page_bounds(after, limit)
                self._page_bounds(through, limit)
                if (type(remaining) is not int or not 0 < after < through
                        or not 0 < remaining <= through-after):
                    raise ValueError("Invalid event batch range")
                anchors = db.execute(
                    "SELECT COUNT(*) FROM task_events e JOIN tasks t ON e.task=t.key "
                    "WHERE t.repository=? AND t.branch=? AND e.seq IN (?,?)",
                    (*scope, after, through)).fetchone()[0]
                if anchors != 2:
                    raise CoordinatorConflict("Event batch boundary missing")
            page = self._event_page(db, scope, after, limit, through)
            left = remaining - len(page["events"])
            if (left < 0 or page["hasMore"] != (left > 0)
                    or (not left and page["nextAfter"] != through)):
                raise CoordinatorConflict("Event batch count changed")
            page["nextCursor"] = ({"scope": scope_id, "after": page["nextAfter"],
                                   "through": through, "remaining": left} if left else None)
            return page

    def audit_event_history(self, session_key, task_key, *, worker_id, authorized):
        """Check retained event continuity and agreement with current state.

        This is a local consistency check, not a cryptographic audit signature.
        A BASELINE can describe only the retained suffix of an older database.
        """
        _authorized(authorized)
        with self._transaction(read_only=True) as db:
            session = self._session(db, session_key, worker_id)
            task = self._task(db, task_key, session)
            return self._history_status(db, task)

    @staticmethod
    def _history_status(db, task):
        rows = db.execute("SELECT * FROM task_events WHERE task=? ORDER BY seq",
                          (task["key"],)).fetchall()
        return LocalCoordinator._audit_rows(task, rows)

    @staticmethod
    def _audit_rows(task, rows):
        reasons = []
        if not rows:
            reasons.append("MISSING_HISTORY")
        else:
            first, last = rows[0], rows[-1]
            if (first["kind"] not in ("REGISTER", "BASELINE")
                    or (first["kind"] == "REGISTER" and
                        (first["revision"], first["state"], first["attempts"]) != (0,"READY",0))):
                reasons.append("INVALID_ORIGIN")
            for event in rows:
                try:
                    _sha(event["head"])
                    _revision(event["revision"])
                except ValueError:
                    reasons.append("INVALID_EVENT_IDENTITY")
                    break
                attempts = event["attempts"]
                if (type(attempts) is not int or not 0 <= attempts <= 3
                        or attempts > event["revision"]
                        or (event["state"] == "BLOCKED" and attempts != 3)
                        or (event["state"] == "READY" and attempts == 3)
                        or (attempts == 0 and event["state"] != "READY")):
                    reasons.append("INVALID_ATTEMPT_HISTORY")
                    break
            else:
                for previous, current in zip(rows, rows[1:]):
                    if not _event_step_valid(previous, current):
                        reasons.append("DISCONTINUOUS_HISTORY")
                        break
            if tuple(last[k] for k in ("revision","state","attempts","head")) != tuple(
                    task[k] for k in ("revision","state","attempts","head")):
                reasons.append("CURRENT_STATE_MISMATCH")
        return {"consistent": not reasons, "reasons": reasons, "events": len(rows),
                "historyComplete": bool(rows and not reasons and rows[0]["kind"] == "REGISTER")}

    def _checked_checkpoint(self, db, task_key, session):
        """Read back before commit so a lost event rolls back all side effects."""
        task = self._task(db, task_key, session)
        if not self._history_status(db, task)["consistent"]:
            raise CoordinatorConflict("Inconsistent task checkpoint")
        return task

    def plan_next(self, session_key, *, worker_id, observed_head, authorized,
                  priorities=None, remaining_seconds=None, estimates=None,
                  reserve_seconds=0, remaining_starts=None, aging_every_starts=None):
        """Select one advisory candidate with dependency, branch and HEAD gates.

        No task is claimed here. The caller must pass the returned revision
        and a fresh observed HEAD to claim; the claim repeats all hard gates.
        Priority is an explicit caller policy, not hidden host telemetry.
        """
        _authorized(authorized)
        _sha(observed_head)
        for name, value in (("remaining_seconds", remaining_seconds),
                            ("remaining_starts", remaining_starts)):
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError("Invalid observed " + name)
        if type(reserve_seconds) is not int or reserve_seconds < 0:
            raise ValueError("Invalid reserve")
        estimates = {} if estimates is None else estimates
        if not isinstance(estimates, dict):
            raise ValueError("Expected estimates map")
        for key, value in estimates.items():
            _key(key)
            if type(value) is not int or value <= 0:
                raise ValueError("Expected positive estimated seconds")
        if aging_every_starts is not None and (type(aging_every_starts) is not int
                                               or not 1 <= aging_every_starts <= 1000):
            raise ValueError("Invalid priority aging interval")
        priorities = {} if priorities is None else priorities
        if not isinstance(priorities, dict):
            raise ValueError("Expected explicit priority map")
        for key, value in priorities.items():
            _key(key)
            if type(value) is not int or not 0 <= value <= 100:
                raise ValueError("Expected integer priority 0–100")
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            scope = (session["repository"], session["branch"])
            occupied = db.execute(
                "SELECT * FROM tasks WHERE repository=? AND branch=? "
                "AND state IN ('CLAIMED','VERIFY','QUARANTINED')", scope).fetchone()
            policy_keys = set(priorities) | set(estimates)
            if occupied is not None:
                # A busy branch needs only the supplied policy identities.
                if policy_keys:
                    try:
                        _require_scoped_tasks(db, scope, list(policy_keys))
                    except KeyError as exc:
                        raise ValueError("Priority or estimate outside authorized scope") from exc
                return {"action": {"CLAIMED":"INSPECT_CLAIM","VERIFY":"VERIFY",
                                   "QUARANTINED":"RECONCILE"}[occupied["state"]],
                        "task": self._view(occupied), "excluded": {}}
            rows = db.execute("SELECT * FROM tasks WHERE repository=? AND branch=? ORDER BY rowid",
                              scope).fetchall()
            by_key = {row["key"]: row for row in rows}
            if not policy_keys <= by_key.keys():
                raise ValueError("Priority or estimate outside authorized scope")
            managed = self._active_admission(db, session)
            window_view = None
            if managed is not None:
                window_view = self._admission_view(managed, self._now(db))
                self._check_admission_charges(db, managed)
                stored_time = window_view["remainingSeconds"]
                stored_starts = window_view["remainingStarts"]
                remaining_seconds = stored_time if remaining_seconds is None else min(remaining_seconds, stored_time)
                remaining_starts = stored_starts if remaining_starts is None else min(remaining_starts, stored_starts)
                reserve_seconds = max(reserve_seconds, window_view["reserveSeconds"])
            ready, excluded = {}, {}
            for row in rows:
                if row["state"] != "READY":
                    continue
                key = row["key"]
                try:
                    deps = _stored_dependencies(row)
                except CoordinatorConflict:
                    excluded[key] = "INVALID_DEPENDENCIES"
                    continue
                if key in deps or any(dep not in by_key for dep in deps):
                    excluded[key] = "INVALID_DEPENDENCIES"
                    continue
                ready[key] = deps
            complete = bool(rows) and all(row["state"] == "DONE" for row in rows)
            needed = by_key.keys() if complete else {
                dep for key, deps in ready.items() if by_key[key]["head"] == observed_head
                for dep in deps if dep in by_key and by_key[dep]["state"] == "DONE"}
            verified = self._verified_keys(db, scope, needed)

            candidates = []
            for key, deps in ready.items():
                row = by_key[key]
                if row["attempts"] >= 3:
                    excluded[key] = "ATTEMPTS_EXHAUSTED"
                elif row["head"] != observed_head:
                    excluded[key] = "HEAD_CHANGED"
                elif any(dep not in verified for dep in deps):
                    excluded[key] = "DEPENDENCY_UNVERIFIED"
                elif remaining_starts == 0:
                    excluded[key] = "START_LIMIT"
                elif remaining_seconds is not None and remaining_seconds <= reserve_seconds:
                    excluded[key] = "TIME_DRAIN"
                elif remaining_seconds is not None and key not in estimates:
                    excluded[key] = "ESTIMATE_MISSING"
                elif remaining_seconds is not None and estimates[key]+reserve_seconds > remaining_seconds:
                    excluded[key] = "TIME_FIT"
                else:
                    candidates.append(row)
            # Read a consistent scoped history once instead of issuing two
            # queries per candidate. The claim still repeats all hard gates.
            if aging_every_starts is not None and candidates:
                scope = (session["repository"], session["branch"])
                first_events = dict(db.execute(
                    "SELECT e.task, MIN(e.seq) FROM task_events e JOIN tasks t ON e.task=t.key "
                    "WHERE t.repository=? AND t.branch=? GROUP BY e.task", scope))
                claim_sequences = [row[0] for row in db.execute(
                    "SELECT e.seq FROM task_events e JOIN tasks t ON e.task=t.key "
                    "WHERE t.repository=? AND t.branch=? AND e.state='CLAIMED' "
                    "AND e.kind='TRANSITION' ORDER BY e.seq", scope)]

            def effective_priority(row):
                base = priorities.get(row["key"],0)
                if aging_every_starts is None:
                    return base
                first = first_events.get(row["key"])
                if first is None:
                    raise CoordinatorConflict("Missing queue history for aging")
                waited = len(claim_sequences) - bisect_right(claim_sequences, first)
                return min(100, base+waited//aging_every_starts)
            chosen = max(candidates, key=effective_priority, default=None)
            if chosen is None:
                return {"action": "COMPLETE" if complete and len(verified) == len(rows)
                        else "NO_ADMISSIBLE_TASK", "task": None, "excluded": excluded}
            if not self._history_status(db, chosen)["consistent"]:
                excluded[chosen["key"]] = "INCONSISTENT_CHECKPOINT"
                return {"action": "RECONCILE", "task": self._view(chosen), "excluded": excluded}
            plan = {"action": "CLAIM_CANDIDATE", "task": self._view(chosen), "excluded": excluded}
            if window_view is not None:
                plan["admission"] = {"windowKey":window_view["windowKey"],
                                     "estimatedSeconds":estimates[chosen["key"]]}
            return plan

    def dashboard(self, session_key, *, worker_id, authorized):
        """One scoped aggregate snapshot; no host metrics or raw IDs."""
        _authorized(authorized)
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            scope = (session["repository"], session["branch"])
            counts = dict.fromkeys(("READY","CLAIMED","VERIFY","QUARANTINED","DONE","BLOCKED"),0)
            attempts = 0
            for state, count, starts in db.execute("SELECT state,COUNT(*),SUM(attempts) FROM tasks WHERE "
                                           "repository=? AND branch=? GROUP BY state", scope):
                if state not in counts:
                    raise CoordinatorConflict("Unknown stored task state")
                counts[state] = count
                attempts += starts
            sessions = db.execute("SELECT COUNT(*) FROM sessions WHERE repository=? AND branch=?",
                                  scope).fetchone()[0]
            events = db.execute("SELECT COUNT(*) FROM task_events e JOIN tasks t ON e.task=t.key "
                                "WHERE t.repository=? AND t.branch=?", scope).fetchone()[0]
            # A DONE label and nonnull fields are not proof of a valid
            # independent receipt. Use the same predicate as admission.
            done = db.execute("SELECT key FROM tasks WHERE repository=? AND branch=? "
                              "AND state='DONE'", scope)
            verified = len(self._verified_keys(db, scope, (item[0] for item in done)))
            window = self._active_admission(db, session)
            budget = None
            if window is not None:
                self._check_admission_charges(db, window)
                state = self._admission_view(window, self._now(db))
                budget = {"remainingSeconds":state["remainingSeconds"],
                          "remainingStarts":state["remainingStarts"],
                          "reserveSeconds":state["reserveSeconds"],
                          "chargedStarts":window["starts"]}
            return {"repository": scope[0], "branch": scope[1], "states": counts,
                    "registeredSessions": sessions, "reservedAttempts": attempts,
                    "retainedEvents": events, "verifiedResults": verified,
                    "admission": budget, "scope": "LOCAL_DATABASE_ONLY"}

    def open_admission(self, session_key, *, worker_id, run_id, duration_seconds,
                       start_limit, reserve_seconds=0, authorized):
        """Open an explicitly authorized local branch-wide admission window.

        A live window cannot be reset by a second session. This is a local
        policy, not a provider quota or a reservation of external capacity.
        """
        _authorized(authorized)
        validate_session_id(run_id)
        _lease_seconds(duration_seconds)
        if type(start_limit) is not int or not 1 <= start_limit <= 1000:
            raise ValueError("Expected start limit 1–1000")
        if type(reserve_seconds) is not int or not 0 <= reserve_seconds < duration_seconds:
            raise ValueError("Invalid admission reserve")
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            scope = (session["repository"], session["branch"])
            key = _digest("admission-v1", *scope, run_id)
            now = self._now(db)
            existing = db.execute("SELECT * FROM admission_windows WHERE key=?", (key,)).fetchone()
            if existing is not None:
                if (existing["deadline_ns"]-existing["opened_ns"] != duration_seconds*10**9
                        or existing["start_limit"] != start_limit
                        or existing["reserve_seconds"] != reserve_seconds):
                    raise CoordinatorConflict("Admission identity already bound")
                return key
            if db.execute("SELECT 1 FROM admission_windows WHERE repository=? AND branch=? "
                          "AND deadline_ns>?", (*scope, now)).fetchone():
                raise CoordinatorConflict("Admission window still active")
            if db.execute("SELECT 1 FROM tasks WHERE repository=? AND branch=? "
                          "AND state IN ('CLAIMED','VERIFY','QUARANTINED')", scope).fetchone():
                raise CoordinatorConflict("Branch has an unresolved claim")
            db.execute("INSERT INTO admission_windows VALUES (?,?,?,?,?,?,0,?)",
                       (key,*scope,now,now+duration_seconds*10**9,start_limit,reserve_seconds))
            return key

    @staticmethod
    def _active_admission(db, row):
        return db.execute("SELECT * FROM admission_windows WHERE repository=? AND branch=? "
                          "ORDER BY opened_ns DESC,key DESC LIMIT 1",
                          (row["repository"],row["branch"])).fetchone()

    @staticmethod
    def _admission_view(row, now):
        if row is None:
            return None
        fields = ("opened_ns", "deadline_ns", "starts", "start_limit", "reserve_seconds")
        if any(type(row[field]) is not int for field in fields):
            raise CoordinatorConflict("Non-integer admission policy")
        duration = row["deadline_ns"] - row["opened_ns"]
        if not (1 <= row["start_limit"] <= 1000
                and 0 <= row["starts"] <= row["start_limit"]
                and 0 < duration <= 3600 * 10**9 and duration % 10**9 == 0
                and row["opened_ns"] <= now
                and 0 <= row["reserve_seconds"]*10**9 < row["deadline_ns"]-row["opened_ns"]):
            raise CoordinatorConflict("Invalid persisted admission window")
        remaining = max(0,(row["deadline_ns"]-now)//10**9)
        return {"windowKey":row["key"],"remainingSeconds":remaining,
                "remainingStarts":row["start_limit"]-row["starts"],
                "reserveSeconds":row["reserve_seconds"],"deadlineNs":row["deadline_ns"]}

    def admission(self, session_key, *, worker_id, authorized):
        """Read the latest durable local window; never expose another scope."""
        _authorized(authorized)
        with self._transaction() as db:
            session = self._session(db, session_key, worker_id)
            window = self._active_admission(db, session)
            view = self._admission_view(window, self._now(db))
            if window is not None:
                self._check_admission_charges(db, window)
            return view

    def _charge_admission(self, db, row, window_key, estimated_seconds):
        """Apply configured branch policy in the same transaction as claim."""
        window = self._active_admission(db, row)
        if window is None:
            if window_key is not None or estimated_seconds is not None:
                raise CoordinatorConflict("Admission window not configured")
            return
        if _key(window_key) != window["key"]:
            raise CoordinatorConflict("Admission window identity changed")
        if type(estimated_seconds) is not int or not 1 <= estimated_seconds <= 3600:
            raise ValueError("Expected bounded positive estimate")
        now = self._now(db)
        state = self._admission_view(window, now)
        self._check_admission_charges(db, window)
        if state["remainingStarts"] == 0:
            raise CoordinatorConflict("Admission start limit exhausted")
        if estimated_seconds+state["reserveSeconds"] > state["remainingSeconds"]:
            raise CoordinatorConflict("Task does not fit admission deadline")
        db.execute("INSERT INTO admission_charges VALUES (?,?,?,?,?)",
                   (window["key"], row["key"], row["attempts"]+1, estimated_seconds, now))
        db.execute("UPDATE admission_windows SET starts=starts+1 WHERE key=?",
                   (window["key"],))

    @staticmethod
    def _check_admission_charges(db, window):
        # A matching count alone cannot establish that these starts belong
        # to this branch or that they fit the original admission policy.
        charges = db.execute(
            "SELECT c.*, t.repository, t.branch, t.attempts FROM admission_charges c "
            "LEFT JOIN tasks t ON t.key=c.task WHERE c.window=? LIMIT 1001",
            (window["key"],))
        count = 0
        for charge in charges:
            count += 1
            if (charge["repository"] != window["repository"]
                    or charge["branch"] != window["branch"]):
                raise CoordinatorConflict("Charge outside admission scope")
            attempt = charge["attempt"]
            if (type(attempt) is not int or type(charge["attempts"]) is not int
                    or not 1 <= attempt <= charge["attempts"] <= 3):
                raise CoordinatorConflict("Invalid charged attempt")
            estimate = charge["estimate_seconds"]
            instant = charge["charged_ns"]
            if (type(estimate) is not int or not 1 <= estimate <= 3600
                    or type(instant) is not int or instant < window["opened_ns"]
                    or instant + (estimate + window["reserve_seconds"]) * 10**9
                    > window["deadline_ns"]):
                raise CoordinatorConflict("Charge outside admission budget")
        if count != window["starts"]:
            raise CoordinatorConflict("Admission charge ledger mismatch")
