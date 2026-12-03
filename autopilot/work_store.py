"""Local durable orchestration reference; not a ChatGPT host integration.

Use a private, trusted directory and one SQLite database shared by cooperating
local workers. No network calls, implicit authorization or distributed lease.
"""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3

from autopilot.concurrency import exclusive_file_lock
from autopilot.work_evidence import verify_work_evidence, work_report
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

    def submit(self, order, *, authorized):
        packet = work_orchestrator(julia_gateway(order, authorized=authorized))
        key = packet["operationKey"]
        with self._transaction() as db:
            row = db.execute("SELECT version,packet FROM work WHERE key=?", (key,)).fetchone()
            if row:
                record = _record(row)
                if any(record["packet"][k] != packet[k] for k in (*IDENTITY, "scope", "criteria")):
                    raise Conflict("Operation key already bound to another order")
                return record
            db.execute("INSERT INTO work VALUES (?,?,?)", (key, 0, _encode(packet)))
            self._event(db, key, 0, packet)
            return {"version": 0, "packet": packet}

    def read(self, key):
        with self._transaction() as db:
            return self._get(db, key)

    def events(self, key):
        with self._transaction() as db:
            self._get(db, key)
            rows = db.execute("SELECT version,state,attempt FROM event WHERE key=? ORDER BY version", (key,))
            return [{"version": v, "state": s, "attempt": a} for v,s,a in rows]

    def _transition(self, key, version, transform):
        if type(version) is not int or version < 0:
            raise ValueError("Expected a nonnegative integer version")
        with self._transaction() as db:
            previous = self._get(db, key)
            if previous["version"] != version:
                raise Conflict("Checkpoint version changed")
            packet = transform(previous["packet"])
            if packet == previous["packet"]:
                return previous, False
            if any(packet[k] != previous["packet"][k] for k in (*IDENTITY, "scope", "criteria")):
                raise Conflict("Immutable order identity changed")
            cursor = db.execute("UPDATE work SET version=?,packet=? WHERE key=? AND version=?",
                                (version+1, _encode(packet), key, version))
            if cursor.rowcount != 1:
                raise Conflict("Checkpoint version changed")
            self._event(db, key, version+1, packet)
            return {"version": version+1, "packet": packet}, True

    def reserve(self, key, version, **capabilities):
        """Record an intent for inspection; do not invoke a host outside dispatch."""
        record, _ = self._transition(key, version,
                                      lambda p: work_dispatcher(p, **capabilities))
        return record

    def dispatch(self, key, version, launch, **capabilities):
        """Invoke a caller-supplied authorized adapter only after durable reservation.

        A crash between reservation and callback leaves an ambiguous pending state.
        Never replay automatically. Callback result is not proof; monitor separately.
        """
        if not callable(launch):
            raise TypeError("An explicit host adapter is required")
        with exclusive_file_lock(self.path):
            record, changed = self._transition(key, version,
                                                lambda p: work_dispatcher(p, **capabilities))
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

    def verify(self, key, version, evidence, *, authenticated, required_checks,
               require_change=True):
        """Commit a complete independent receipt summary using checkpoint CAS.

        Caller supplies trusted policy and independently authenticated evidence.
        Keep underlying evidence in a private verifier log for later inspection.
        """
        record, _ = self._transition(key, version,
            lambda p: verify_work_evidence(p, evidence, authenticated=authenticated,
                                           required_checks=required_checks,
                                           require_change=require_change))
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
