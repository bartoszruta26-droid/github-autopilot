"""AP-036 private local one-shot operation ledger.

Trusted cooperating local callers only. No transport, retry, permission grant,
distributed fencing or remote execution. Original handoff stays in the caller's
authorized store; this ledger retains hashes, not payloads or credentials.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import stat
from autopilot.application_registry import _validate_command, _hash, verify_receipt
from autopilot.time_budget import _instant

class LedgerConflict(RuntimeError):
    """Retained operation or database identity differs."""

def _allowed(authorized,authenticated):
    if type(authorized) is not bool or type(authenticated) is not bool:
        raise ValueError("Explicit authorization and authentication required")
    return authorized and authenticated

class ApplicationLedger:
    """One local reservation per operation key across all sessions/targets.

    Reservations never expire into executable work. Any crash or unknown
    result requires reconciliation; no automatic deletion/reset is offered.
    Use a dedicated private directory on a reliable local filesystem.
    """
    def __init__(self,path):
        p=Path(path).absolute()
        if p.is_symlink() or p.parent.resolve()!=p.parent:
            raise ValueError("Unsafe ledger path")
        self.path=p
        d=p.parent.stat()
        if not stat.S_ISDIR(d.st_mode) or d.st_uid!=os.geteuid() or d.st_mode&0o077:
            raise ValueError("Ledger directory must be owner-only")
        self._directory=(d.st_dev,d.st_ino)
        if not hasattr(os,"O_NOFOLLOW"):
            raise RuntimeError("Safe ledger unavailable")
        try:
            fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        self._identity=None
        self._identity=self._check()
        with self._transaction() as db:
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
            if tables and tables!={"ledger_meta","operations"}:
                raise LedgerConflict("Not an application ledger")
            if not tables:
                db.execute("CREATE TABLE ledger_meta (version INTEGER PRIMARY KEY CHECK(version=1))")
                db.execute("INSERT INTO ledger_meta VALUES (1)")
                db.execute("CREATE TABLE operations (key TEXT PRIMARY KEY, command TEXT NOT NULL, handoff TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('RESERVED','VERIFIED')), verification TEXT, CHECK((state='RESERVED' AND verification IS NULL) OR (state='VERIFIED' AND verification IS NOT NULL)))")
            if db.execute("SELECT version FROM ledger_meta").fetchall()!=[(1,)]:
                raise LedgerConflict("Unknown ledger version")
    def _check(self):
        d=self.path.parent.lstat()
        if (not stat.S_ISDIR(d.st_mode) or d.st_uid!=os.geteuid() or d.st_mode&0o077
                or (d.st_dev,d.st_ino)!=self._directory):
            raise LedgerConflict("Ledger directory identity or privacy changed")
        f=self.path.lstat()
        if (not stat.S_ISREG(f.st_mode) or f.st_uid!=os.geteuid() or f.st_nlink!=1 or f.st_mode&0o077):
            raise ValueError("Ledger file must be owner-only regular file")
        identity=(f.st_dev,f.st_ino)
        if self._identity is not None and identity!=self._identity:
            raise LedgerConflict("Ledger database replaced")
        return identity
    @contextmanager
    def _transaction(self):
        self._check()
        db=sqlite3.connect(str(self.path),timeout=5)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            self._check()
            yield db
            self._check()
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()
    @staticmethod
    def _key(command):
        return _hash(["APAPP-operation-v1",command["operationKey"]])
    @staticmethod
    def _read(db,key):
        row=db.execute("SELECT command,handoff,state,verification FROM operations WHERE key=?",(key,)).fetchone()
        if row is not None:
            c,h,state,v=row
            def digest(x):
                return isinstance(x,str) and len(x)==64 and all(y in "0123456789abcdef" for y in x)
            if (not digest(c) or not digest(h) or state not in ("RESERVED","VERIFIED")
                    or (state=="RESERVED" and v is not None)
                    or (state=="VERIFIED" and not digest(v))):
                raise LedgerConflict("Invalid retained ledger row")
        return row
    def reserve(self,command,*,authorized,authenticated,observed_at):
        _validate_command(command)
        if not _allowed(authorized,authenticated) or observed_at is None:
            return {"status":"BLOCKED"}
        now=_instant(observed_at)
        if not _instant(command["observedAt"])<=now<_instant(command["expiresAt"]):
            return {"status":"BLOCKED"}
        key=self._key(command)
        with self._transaction() as db:
            old=self._read(db,key)
            if old is not None:
                if old[0]!=command["commandId"]:
                    return {"status":"IDENTITY_CONFLICT"}
                return {"status":"VERIFY_EXISTING" if old[2]=="VERIFIED" else "RECONCILE"}
            db.execute("INSERT INTO operations VALUES (?,?,?,'RESERVED',NULL)",
                       (key,command["commandId"],command["handoffSha256"]))
            return {"status":"RESERVED","commandId":command["commandId"]}
    def record_verified(self,command,receipt,*,authorized,authenticated,
                        independent_readback,readback_evidence,observed_at):
        _validate_command(command)
        if not _allowed(authorized,authenticated):
            return {"status":"BLOCKED"}
        result=verify_receipt(command,receipt,authenticated=authenticated,
                    independent_readback=independent_readback,
                    readback_evidence=readback_evidence,observed_at=observed_at)
        if result["status"]!="VERIFIED":
            return result
        evidence=_hash([receipt,result])
        with self._transaction() as db:
            key=self._key(command)
            old=self._read(db,key)
            if old is None or old[:2]!=(command["commandId"],command["handoffSha256"]):
                return {"status":"RECONCILE","reason":"ORIGINAL_RESERVATION_REQUIRED"}
            if old[2]=="VERIFIED":
                if old[3]!=evidence:
                    return {"status":"RECONCILE","reason":"VERIFICATION_CHANGED"}
            else:
                changed=db.execute("UPDATE operations SET state='VERIFIED',verification=? WHERE key=? AND state='RESERVED'",
                                   (evidence,key))
                if changed.rowcount!=1:
                    raise LedgerConflict("Reservation changed")
            return result

    def status(self,command,*,authorized,authenticated,observed_at):
        """Read retained local state, not the current remote effect.

        Fresh authorization for the status read is required independently of
        the original dispatch grant. Expiry of that grant never erases a
        reservation or makes it executable. The caller must supply the exact
        original handoff; even a new observation of the same stable command
        cannot substitute for it. No status response permits dispatch.
        """
        _validate_command(command)
        def response(status,**fields):
            return {"status":status,"remoteEffectVerified":False,
                    "dispatchAuthorized":False,**fields}
        if not _allowed(authorized,authenticated) or observed_at is None:
            return response("BLOCKED")
        if _instant(observed_at)<_instant(command["observedAt"]):
            return response("BLOCKED")
        with self._transaction() as db:
            row=self._read(db,self._key(command))
            if row is None:
                return response("NOT_RECORDED")
            if row[:2]!=(command["commandId"],command["handoffSha256"]):
                return response("IDENTITY_CONFLICT")
            if row[2]=="VERIFIED":
                return response("VERIFY_EXISTING",localState="VERIFIED",
                                verificationSha256=row[3])
            return response("RECONCILE",localState="RESERVED")
