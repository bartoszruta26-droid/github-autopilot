"""Local durable orchestration reference; not a ChatGPT host integration.

Use a private, trusted directory and one SQLite database shared by cooperating
local workers. No network calls, implicit authorization or distributed lease.
"""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import re

from autopilot.concurrency import exclusive_file_lock, session_state_key
from autopilot.work_watchdog import inspect_work
from autopilot.time_budget import _instant, validate_budget
from autopilot.work_evidence import (verify_work_evidence, work_report, EvidenceError,
                                    failure_reconciled, reconcile_work_failure)
from autopilot.work_orchestration import (
    IDENTITY, julia_gateway, work_orchestrator, work_dispatcher,
    work_monitor, work_recovery,
)

class Conflict(RuntimeError):
    """Stale version or conflicting order; reconcile before retrying."""

def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)

def _record(row):
    return {"version": row[0], "packet": json.loads(row[1])}

class WorkStore:
    """SQLite transaction boundaries provide local compare-and-swap semantics."""

    def __init__(self, path):
        self.path = Path(path)
        if self.path.is_symlink() or not self.path.parent.is_dir():
            raise ValueError("Use a trusted existing private directory")
        self.path = self.path.resolve()
        with self._transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS work (key TEXT PRIMARY KEY, version INTEGER NOT NULL, packet TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS event (key TEXT NOT NULL, version INTEGER NOT NULL, state TEXT NOT NULL, attempt INTEGER NOT NULL, PRIMARY KEY(key,version))")
            db.execute("CREATE TABLE IF NOT EXISTS watchdog (key TEXT PRIMARY KEY REFERENCES work(key), payload TEXT NOT NULL)")

    @contextmanager
    def _transaction(self):
        db = sqlite3.connect(str(self.path), timeout=5)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _get(db, key):
        row = db.execute("SELECT version,packet FROM work WHERE key=?", (key,)).fetchone()
        if row is None:
            raise KeyError(key)
        return _record(row)

    @staticmethod
    def _event(db, key, version, packet):
        db.execute("INSERT INTO event VALUES (?,?,?,?)",
                   (key, version, packet["state"], packet["attempts"]))

    @staticmethod
    def _policy(required_checks, require_change):
        if (type(require_change) is not bool
                or not isinstance(required_checks, (list, tuple))
                or not required_checks
                or not all(isinstance(c, str) and c.strip() and len(c) <= 4096
                           and not any(ord(ch)<32 or ord(ch)==127 for ch in c)
                           for c in required_checks)
                or len(set(required_checks)) != len(required_checks)):
            raise EvidenceError("Invalid trusted verification policy")
        return dict(requiredChecks=sorted(required_checks), requireChange=require_change)

    def submit(self, order, *, authorized, required_checks, require_change=True):
        packet = work_orchestrator(julia_gateway(order, authorized=authorized))
        packet["verificationPolicy"] = self._policy(required_checks, require_change)
        key = packet["operationKey"]
        with self._transaction() as db:
            row = db.execute("SELECT version,packet FROM work WHERE key=?", (key,)).fetchone()
            if row:
                record = _record(row)
                if any(record["packet"].get(k) != packet[k] for k in (*IDENTITY, "scope", "criteria", "verificationPolicy")):
                    raise Conflict("Operation key already bound to another order")
                return record
            db.execute("INSERT INTO work VALUES (?,?,?)", (key, 0, _encode(packet)))
            self._event(db, key, 0, packet)
            return {"version": 0, "packet": packet}

    def read(self, key):
        with self._transaction() as db:
            return self._get(db, key)

    def observe_watchdog(self, key, version, *, observed_at, authorized,
                         thresholds=None, time_budget=None, reserve_seconds=0,
                         rate_limited=False, retry_at=None):
        """One durable local observation; never dispatch or retry a task.

        Serialize observations against the exact Work version. Retain the
        original time budget and provider hold across cooperating restarts.
        """
        if authorized is not True:
            raise PermissionError("Watchdog observation not authorized")
        if type(version) is not int or version < 0:
            raise ValueError("Expected a nonnegative integer version")
        if type(rate_limited) is not bool or (retry_at is not None and not rate_limited):
            raise ValueError("Explicit rate-limit observation required")
        if retry_at is not None:
            retry_at = _instant(retry_at).isoformat()
        if time_budget is not None:
            validate_budget(time_budget)
        with self._transaction() as db:
            record = self._get(db, key)
            if record["version"] != version:
                raise Conflict("Checkpoint version changed")
            row = db.execute("SELECT payload FROM watchdog WHERE key=?", (key,)).fetchone()
            saved = (json.loads(row[0]) if row else
                     {"snapshot": None, "budget": None, "rateLimited": False, "retryAt": None, "unknownHold": False})
            # Preserve legacy snapshots and the last known embargo watermark.
            if isinstance(saved, dict) and "unknownHold" not in saved:
                saved["unknownHold"] = saved.get("rateLimited") is True and saved.get("retryAt") is None
            if (not isinstance(saved, dict) or set(saved) !=
                    {"snapshot", "budget", "rateLimited", "retryAt", "unknownHold"}
                    or type(saved["rateLimited"]) is not bool
                    or type(saved["unknownHold"]) is not bool
                    or (saved["unknownHold"] and not saved["rateLimited"])
                    or (saved["retryAt"] is not None and not saved["rateLimited"])):
                raise Conflict("Invalid durable watchdog state")
            if saved["retryAt"] is not None:
                _instant(saved["retryAt"])
            budget = saved["budget"]
            if budget is not None:
                validate_budget(budget)
                if time_budget is not None:
                    if any(_instant(time_budget[k]) != _instant(budget[k])
                           for k in ("startedAt", "deadlineAt")):
                        raise Conflict("Original watchdog budget cannot be reset")
                    if _instant(time_budget["lastObservedAt"]) > _instant(budget["lastObservedAt"]):
                        budget = time_budget
            else:
                budget = time_budget
            held, until = saved["rateLimited"], saved["retryAt"]
            unknown = saved["unknownHold"]
            if rate_limited:
                held = True
                # Unknown embargo blocks reads but must not erase a known floor.
                # A new trusted timestamp resolves unknown without shortening it.
                unknown = retry_at is None
                if retry_at is not None and (until is None or _instant(retry_at) > _instant(until)):
                    until = retry_at
            result = inspect_work(record, observed_at=observed_at, authorized=True,
                                  previous=saved["snapshot"], thresholds=thresholds,
                                  time_budget=budget, reserve_seconds=reserve_seconds,
                                  rate_limited=held, retry_at=None if unknown else until)
            persisted = {"snapshot": result["snapshot"],
                         "budget": result["time"]["budget"] if result["time"] is not None else budget,
                         "rateLimited": held, "retryAt": until, "unknownHold": unknown}
            db.execute("INSERT INTO watchdog(key,payload) VALUES (?,?) "
                       "ON CONFLICT(key) DO UPDATE SET payload=excluded.payload",
                       (key, _encode(persisted)))
            return {**result, "recordVersion": version, "watchdogPersisted": True}

    def events(self, key):
        with self._transaction() as db:
            self._get(db, key)
            rows = db.execute("SELECT version,state,attempt FROM event WHERE key=? ORDER BY version", (key,))
            return [{"version": v, "state": s, "attempt": a} for v,s,a in rows]

    def _transition(self, key, version, transform, *, dispatch_head=None):
        if type(version) is not int or version < 0:
            raise ValueError("Expected a nonnegative integer version")
        with self._transaction() as db:
            previous = self._get(db, key)
            if previous["version"] != version:
                raise Conflict("Checkpoint version changed")
            packet = transform(previous["packet"])
            if packet == previous["packet"]:
                return previous, False
            if any(packet.get(k) != previous["packet"].get(k) for k in (*IDENTITY, "scope", "criteria", "verificationPolicy")):
                raise Conflict("Immutable order identity changed")
            if dispatch_head is not None and packet["state"] == "DISPATCH_PENDING":
                policy = packet.get("verificationPolicy")
                if not isinstance(policy, dict) or policy != self._policy(
                        policy.get("requiredChecks"), policy.get("requireChange")):
                    raise EvidenceError("Missing or invalid pinned verification policy")
                if packet["head"] != dispatch_head:
                    raise Conflict("Repository head changed before dispatch")
                for (other_json,) in db.execute("SELECT packet FROM work WHERE key<>?", (key,)):
                    other = json.loads(other_json)
                    if (other["repository"].lower() == packet["repository"].lower()
                            and other["branch"] == packet["branch"]
                            and (other["state"] in {"DISPATCH_PENDING", "RUNNING", "VERIFY_PENDING"}
                                 or (other["state"] == "FAILED" and not failure_reconciled(other)))):
                        raise Conflict("Another task owns this repository branch")
            cursor = db.execute("UPDATE work SET version=?,packet=? WHERE key=? AND version=?",
                                (version+1, _encode(packet), key, version))
            if cursor.rowcount != 1:
                raise Conflict("Checkpoint version changed")
            self._event(db, key, version+1, packet)
            return {"version": version+1, "packet": packet}, True

    @staticmethod
    def _check_dispatch_head(observed_head):
        if not isinstance(observed_head, str) or re.fullmatch(r"[a-f0-9]{40}", observed_head) is None:
            raise ValueError("Fresh repository head required")

    def session_queue(self, *, repository, branch, session_id, authorized):
        """Private FIFO snapshot for an externally authorized session.

        This is a read, not a reservation. The dispatcher repeats branch
        exclusion and version checks inside its write transaction.
        """
        if authorized is not True:
            raise PermissionError("Queue access not authorized")
        session_state_key(repository, branch, session_id)
        with self._transaction() as db:
            rows = []
            for version, payload in db.execute("SELECT version,packet FROM work ORDER BY rowid"):
                p = json.loads(payload)
                if (p["repository"].lower() == repository.lower() and p["branch"] == branch
                        and p["sessionId"] == session_id):
                    rows.append(dict(operationKey=p["operationKey"], taskId=p["taskId"],
                                     state=p["state"], version=version, attempts=p["attempts"]))
            return rows

    def reserve(self, key, version, *, observed_head, **capabilities):
        """Record an intent; do not invoke a host outside dispatch."""
        self._check_dispatch_head(observed_head)
        record, _ = self._transition(key, version,
                                      lambda p: work_dispatcher(p, **capabilities),
                                      dispatch_head=observed_head)
        return record

    def dispatch(self, key, version, launch, *, observed_head, **capabilities):
        """Invoke a caller-supplied authorized adapter only after durable reservation.

        A crash between reservation and callback leaves an ambiguous pending state.
        Never replay automatically. Callback result is not proof; monitor separately.
        """
        if not callable(launch):
            raise TypeError("An explicit host adapter is required")
        self._check_dispatch_head(observed_head)
        with exclusive_file_lock(self.path):
            record, changed = self._transition(key, version,
                                                lambda p: work_dispatcher(p, **capabilities),
                                                dispatch_head=observed_head)
            if changed and record["packet"]["state"] == "DISPATCH_PENDING":
                launch(json.loads(_encode(record["packet"])))
            return self.read(key)

    def monitor(self, key, version, observation, *, authenticated):
        """Work observations cannot independently certify their own result."""
        if type(authenticated) is not bool:
            raise ValueError("Explicit authentication observation required")
        if not authenticated:
            raise PermissionError("Untrusted Work observation")
        record, _ = self._transition(key, version,
            lambda p: work_monitor(p, observation))
        return record

    def verify(self, key, version, evidence, *, authenticated):
        """Use the immutable policy pinned when the trusted order was accepted."""
        if authenticated is not True:
            raise PermissionError("Independent verifier not authenticated")
        def verify_packet(packet):
            policy = packet.get("verificationPolicy")
            if not isinstance(policy, dict):
                raise EvidenceError("Legacy order lacks pinned policy; reconcile externally")
            canonical = self._policy(policy.get("requiredChecks"), policy.get("requireChange"))
            if policy != canonical:
                raise EvidenceError("Invalid stored policy")
            return verify_work_evidence(packet, evidence, authenticated=True,
                                        required_checks=canonical["requiredChecks"],
                                        require_change=canonical["requireChange"])
        record, _ = self._transition(key, version, verify_packet)
        return record

    def reconcile_failed(self, key, version, evidence, *, observed_head, authenticated):
        """Keep failed branch quarantined until independent reconciliation."""
        if authenticated is not True:
            raise PermissionError("Failure verifier not authenticated")
        self._check_dispatch_head(observed_head)
        with exclusive_file_lock(self.path):
            record, _ = self._transition(key, version,
                lambda p: reconcile_work_failure(p, evidence, observed_head=observed_head,
                                                 authenticated=True))
            return record

    def report(self, key):
        """Minimal report from the persisted checkpoint, without private IDs."""
        return work_report(self.read(key)["packet"])

    def recover(self, key, version, *, probe, authorized):
        """Probe current effect under the same local gate as dispatch.

        The caller supplies authoritative transport evidence, not a cached
        absence or a guess from an eventually consistent listing. A probe
        failure leaves the pending state unchanged; a CAS conflict must be
        reconciled. The local gate does not protect remote workers.
        """
        if type(authorized) is not bool:
            raise ValueError("Explicit authorization observation required")
        if not callable(probe):
            raise TypeError("An explicit fresh effect probe is required")
        if type(version) is not int or version < 0:
            raise ValueError("Expected a nonnegative integer version")
        with exclusive_file_lock(self.path):
            previous = self.read(key)
            if previous["version"] != version:
                raise Conflict("Checkpoint version changed")
            packet = previous["packet"]
            if not authorized or packet["state"] != "DISPATCH_PENDING" or packet["workId"] is not None:
                return previous
            effect = probe(json.loads(_encode(packet)))
            record, _ = self._transition(key, version,
                lambda p: work_recovery(p, effect=effect, authorized=authorized))
            return record
