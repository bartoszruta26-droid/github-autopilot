"""Local coordinator reference; never invokes a host or authorizes remote I/O.

Use a dedicated database in a trusted private local directory. Callers must
authenticate and authorize each operation externally. SQLite is not a
distributed lock, and this store does not coordinate with independent WorkStore
instances or GitHub clients.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat

from autopilot.concurrency import session_state_key, validate_session_id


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


def _key(value):
    if (not isinstance(value, str) or len(value) != 64
            or any(ch not in "0123456789abcdef" for ch in value)):
        raise ValueError("Expected opaque coordinator key")
    return value


class LocalCoordinator:
    """Dedicated, durable SQLite registry with explicit local scope."""

    def __init__(self, path):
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
        self._check_file()
        with self._transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS coordinator_meta "
                       "(name TEXT PRIMARY KEY, version INTEGER NOT NULL)")
            db.execute("INSERT OR IGNORE INTO coordinator_meta VALUES ('local-v1', 1)")
            if db.execute("SELECT version FROM coordinator_meta WHERE name='local-v1'").fetchone()[0] != 1:
                raise ValueError("Unsupported coordinator schema")
            db.execute("CREATE TABLE IF NOT EXISTS sessions "
                       "(key TEXT PRIMARY KEY, repository TEXT NOT NULL, "
                       "branch TEXT NOT NULL, worker TEXT NOT NULL)")

    def _check_file(self):
        info = self.path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_nlink != 1 or info.st_mode & 0o077):
            raise ValueError("Coordinator database must be an owner-only regular file")

    @contextmanager
    def _transaction(self):
        self._check_file()
        db = sqlite3.connect(str(self.path), timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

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
        with self._transaction() as db:
            row = self._session(db, session_key, worker_id)
            return {"sessionKey": row["key"], "repository": row["repository"],
                    "branch": row["branch"]}
