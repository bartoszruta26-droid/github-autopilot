"""AP-036 private local one-shot operation ledger.

Trusted cooperating local callers only. No transport, retry, permission grant,
distributed fencing or remote execution. Original handoff stays in the caller's
authorized store; this ledger retains hashes, not payloads or credentials.
"""
from contextlib import contextmanager
import os
import json
from autopilot import application_events as events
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
            if tables and tables not in ({"ledger_meta","operations"}, {"ledger_meta","operations","event_cursors"}):
                raise LedgerConflict("Not an application ledger")
            if not tables:
                db.execute("CREATE TABLE ledger_meta (version INTEGER PRIMARY KEY CHECK(version=1))")
                db.execute("INSERT INTO ledger_meta VALUES (1)")
                db.execute("CREATE TABLE operations (key TEXT PRIMARY KEY, command TEXT NOT NULL, handoff TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('RESERVED','VERIFIED')), verification TEXT, CHECK((state='RESERVED' AND verification IS NULL) OR (state='VERIFIED' AND verification IS NOT NULL)))")
            version=db.execute("SELECT version FROM ledger_meta").fetchall()
            if version==[(1,)] and "event_cursors" not in tables:
                db.execute("CREATE TABLE event_cursors (key TEXT PRIMARY KEY REFERENCES operations(key), revision INTEGER NOT NULL CHECK(revision>=0), state TEXT NOT NULL)")
                db.execute("DROP TABLE ledger_meta")
                db.execute("CREATE TABLE ledger_meta (version INTEGER PRIMARY KEY CHECK(version=2))")
                db.execute("INSERT INTO ledger_meta VALUES (2)")
                version=[(2,)]
            elif version not in ([(2,)],[(3,)]) or "event_cursors" not in tables:
                raise LedgerConflict("Unknown or incomplete ledger version")
            columns={r[1] for r in db.execute("PRAGMA table_info(event_cursors)")}
            if version==[(2,)]:
                if columns!={"key","revision","state"}:
                    raise LedgerConflict("Unexpected v2 cursor schema")
                db.execute("ALTER TABLE event_cursors ADD COLUMN resume_eligible INTEGER NOT NULL DEFAULT 0 CHECK(resume_eligible IN (0,1))")
                db.execute("ALTER TABLE event_cursors ADD COLUMN resume_count INTEGER NOT NULL DEFAULT 0 CHECK(resume_count BETWEEN 0 AND 3)")
                db.execute("DROP TABLE ledger_meta")
                db.execute("CREATE TABLE ledger_meta (version INTEGER PRIMARY KEY CHECK(version=3))")
                db.execute("INSERT INTO ledger_meta VALUES (3)")
            elif columns!={"key","revision","state","resume_eligible","resume_count"}:
                raise LedgerConflict("Unexpected v3 cursor schema")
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
            db.execute("PRAGMA foreign_keys=ON")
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


    @staticmethod
    def _cursor_response(action,**fields):
        return {"action":action,"remoteEffectVerified":False,
                "dispatchAuthorized":False,**fields}

    def _cursor_access(self,command,authorized,authenticated,observed_at):
        _validate_command(command)
        if not _allowed(authorized,authenticated) or observed_at is None:
            return False
        return _instant(observed_at)>=_instant(command["observedAt"])

    def _cursor(self,db,command):
        key=self._key(command)
        row=self._read(db,key)
        if row is None:
            return None,"RECONCILE"
        if row[:2]!=(command["commandId"],command["handoffSha256"]):
            return None,"IDENTITY_CONFLICT"
        retained=db.execute("SELECT revision,state,resume_eligible,resume_count FROM event_cursors WHERE key=?",(key,)).fetchone()
        if retained is None:
            return None,"VERIFY_EXISTING" if row[2]=="VERIFIED" else "NOT_RECORDED"
        revision,raw,eligible,count=retained
        if type(eligible) is not int or eligible not in (0,1) or type(count) is not int or not 0<=count<=3:
            raise LedgerConflict("Invalid reconnect metadata")
        if type(revision) is not int or not 0<=revision<=2**53-1 or not isinstance(raw,str) or len(raw)>8192:
            raise LedgerConflict("Invalid retained cursor")
        try:
            state=json.loads(raw,object_pairs_hook=events._unique_pairs)
            events._validate_state(state,command)
        except (ValueError,TypeError,KeyError,RecursionError) as exc:
            raise LedgerConflict("Invalid retained cursor state") from exc
        if eligible and (state["state"]!="POLL" or count>=3):
            raise LedgerConflict("Invalid reconnect eligibility")
        return (revision,state,bool(eligible),count),"VERIFY_EXISTING" if row[2]=="VERIFIED" else "RECORDED"

    def start_event_cursor(self,command,*,stream_id,protocol,authorized,authenticated,observed_at):
        """Create a single cursor only for the exact existing reservation."""
        if not self._cursor_access(command,authorized,authenticated,observed_at):
            return self._cursor_response("BLOCKED")
        proposed=events.start_stream(command,stream_id=stream_id,protocol=protocol,
                         authorized=authorized,authenticated=authenticated,observed_at=observed_at)
        if proposed["state"]!="OPEN":
            return self._cursor_response("BLOCKED")
        with self._transaction() as db:
            prior,action=self._cursor(db,command)
            if action=="RECORDED":
                return self._cursor_response("RECONCILE")
            if action!="NOT_RECORDED":
                return self._cursor_response(action)
            db.execute("INSERT INTO event_cursors (key,revision,state) VALUES (?,?,?)",
                       (self._key(command),0,json.dumps(proposed,sort_keys=True)))
            return self._cursor_response("CURSOR_CREATED",revision=0,state=proposed)

    def event_cursor(self,command,*,authorized,authenticated,observed_at):
        """Read an authenticated retained cursor without granting dispatch."""
        if not self._cursor_access(command,authorized,authenticated,observed_at):
            return self._cursor_response("BLOCKED")
        with self._transaction() as db:
            prior,action=self._cursor(db,command)
            if prior is None:
                return self._cursor_response(action)
            revision,state,eligible,count=prior
            if _instant(observed_at)<_instant(state["lastObservedAt"]):
                return self._cursor_response("BLOCKED")
            return self._cursor_response(action,revision=revision,state=state,resumeEligible=eligible,resumeCount=count)

    def advance_event_cursor(self,command,raw,*,expected_revision,authorized,authenticated,observed_at):
        """Atomically classify and retain the next event; malformed input polls."""
        if type(expected_revision) is not int or not 0<=expected_revision<2**53-1:
            raise ValueError("Expected bounded cursor revision")
        if not self._cursor_access(command,authorized,authenticated,observed_at):
            return self._cursor_response("BLOCKED")
        with self._transaction() as db:
            prior,action=self._cursor(db,command)
            if prior is None or action!="RECORDED":
                return self._cursor_response(action)
            revision,state,eligible,count=prior
            if revision!=expected_revision:
                raise LedgerConflict("Stale cursor revision")
            try:
                result=events.observe_frame(state,command,raw,authorized=authorized,
                          authenticated=authenticated,observed_at=observed_at)
            except ValueError:
                result=events.disconnect(state,command,authorized=authorized,authenticated=authenticated)
            updated=result["state"]
            if updated!=state:
                revision+=1
                changed=db.execute("UPDATE event_cursors SET revision=?,state=?,resume_eligible=0 WHERE key=? AND revision=?",
                       (revision,json.dumps(updated,sort_keys=True),self._key(command),expected_revision))
                if changed.rowcount!=1:
                    raise LedgerConflict("Cursor revision changed")
            return dict(result,revision=revision)


    def _save_cursor_transition(self,db,command,revision,state,eligible,count):
        if not 0<=revision<2**53-1:
            raise LedgerConflict("Cursor revision exhausted")
        changed=db.execute("UPDATE event_cursors SET revision=?,state=?,resume_eligible=?,resume_count=? WHERE key=? AND revision=?",
                           (revision+1,json.dumps(state,sort_keys=True),int(eligible),count,
                            self._key(command),revision))
        if changed.rowcount!=1:
            raise LedgerConflict("Cursor revision changed")
        return revision+1

    def disconnect_event_cursor(self,command,*,expected_revision,authorized,authenticated,observed_at,
                                connection_closed=False):
        """Persist a disconnect or uncertain receive; only confirmed closure may resume."""
        if type(connection_closed) is not bool:
            raise ValueError("Explicit connection closure observation required")
        if type(expected_revision) is not int or not 0<=expected_revision<2**53-1:
            raise ValueError("Expected bounded cursor revision")
        if not self._cursor_access(command,authorized,authenticated,observed_at):
            return self._cursor_response("BLOCKED")
        now=_instant(observed_at)
        with self._transaction() as db:
            prior,action=self._cursor(db,command)
            if prior is None or action!="RECORDED":
                return self._cursor_response(action)
            revision,state,eligible,count=prior
            if revision!=expected_revision:
                raise LedgerConflict("Stale cursor revision")
            current=_instant(state["lastObservedAt"])<=now<_instant(command["expiresAt"])
            candidate=connection_closed and (state["state"]=="OPEN" or eligible) and current and count<3
            result=events.disconnect(state,command,authorized=authorized,authenticated=authenticated)
            updated=result["state"]
            if state["state"]=="OPEN" and current:
                updated=events._seal(dict(updated,lastObservedAt=now.isoformat()))
            if updated!=state or candidate!=eligible:
                revision=self._save_cursor_transition(db,command,revision,updated,candidate,count)
            return dict(result,state=updated,revision=revision,resumeEligible=candidate,resumeCount=count)

    def resume_event_cursor(self,command,ack,*,expected_revision,previous_connection_closed,
                            authorized,authenticated,observed_at):
        """Accept only a fresh exact authenticated resume acknowledgement.

        Caller actually verifies transport identity and prior connection closure.
        This only reopens local observation, never executes or retries a command.
        """
        if (type(expected_revision) is not int or not 0<=expected_revision<2**53-1
                or type(previous_connection_closed) is not bool):
            raise ValueError("Invalid resume observation")
        if not self._cursor_access(command,authorized,authenticated,observed_at):
            return self._cursor_response("BLOCKED")
        now=_instant(observed_at)
        if now>=_instant(command["expiresAt"]) or not previous_connection_closed:
            return self._cursor_response("BLOCKED")
        with self._transaction() as db:
            prior,action=self._cursor(db,command)
            if prior is None or action!="RECORDED":
                return self._cursor_response(action)
            revision,state,eligible,count=prior
            if revision!=expected_revision:
                raise LedgerConflict("Stale cursor revision")
            if not eligible or state["state"]!="POLL" or count>=3:
                return self._cursor_response("POLL_RECONCILE",revision=revision,state=state)
            keys=("streamId","commandId","handoffSha256","sequence","lastEventSha256","protocol")
            events._shape(ack,set(keys)|{"evidenceId","observedAt","disconnectRevision"})
            if (not events._opaque(ack["evidenceId"])
                    or type(ack["disconnectRevision"]) is not int
                    or ack["disconnectRevision"]!=revision
                    or any(type(ack[k]) is not type(state[k]) or ack[k]!=state[k] for k in keys)
                    or not _instant(state["lastObservedAt"])<=_instant(ack["observedAt"])<=now):
                return self._cursor_response("POLL_RECONCILE",revision=revision,state=state)
            updated=events._seal(dict(state,state="OPEN",lastObservedAt=now.isoformat()))
            revision=self._save_cursor_transition(db,command,revision,updated,False,count+1)
            return self._cursor_response("RESUME_OBSERVATION",revision=revision,state=updated,
                         resumeEligible=False,resumeCount=count+1)
