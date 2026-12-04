"""AP-038 local, bounded application event correlation.

The authenticated caller observes negotiation, clock, authorization and events.
No socket, connection, retry, polling request or execution is performed here.
Keep the original handoff and latest stream state in trusted caller storage.
"""
from autopilot.application_registry import _validate_command, _hash, _shape, _opaque
from autopilot.time_budget import _instant

PROTOCOL="APAPP-EVENT/1"
_BIND=("applicationId","instanceId","transportId","session",
       "commandId","handoffSha256","operationKey")
_EVENT_FIELDS=set(_BIND)|{"protocol","streamId","sequence","kind","observedAt","evidenceId"}
_STATE_FIELDS={"state","streamId","protocol","commandId","handoffSha256",
               "sequence","lastEventSha256","lastEventAt","lastObservedAt","stateSha256"}
_KINDS={"RUNNING","SUCCESS","FAILED","CANCELLED","UNKNOWN"}
_MAX_SEQUENCE=2**53-1

def _allowed(authorized,authenticated):
    if type(authorized) is not bool or type(authenticated) is not bool:
        raise ValueError("Explicit authorization and authentication required")
    return authorized and authenticated

def _seal(state):
    row={k:v for k,v in state.items() if k!="stateSha256"}
    return dict(row,stateSha256=_hash(row))

def _validate_state(state,command):
    _validate_command(command)
    _shape(state,_STATE_FIELDS)
    if (state["state"] not in ("OPEN","POLL","BLOCKED")
            or state["protocol"]!=PROTOCOL or not _opaque(state["streamId"])
            or state["commandId"]!=command["commandId"]
            or state["handoffSha256"]!=command["handoffSha256"]
            or type(state["sequence"]) is not int
            or not 0<=state["sequence"]<=_MAX_SEQUENCE
            or state["stateSha256"]!=_seal(state)["stateSha256"]):
        raise ValueError("Invalid retained stream state")
    if state["sequence"]==0:
        if state["lastEventSha256"] is not None or state["lastEventAt"] is not None:
            raise ValueError("Unobserved stream has event metadata")
    else:
        digest=state["lastEventSha256"]
        if (not isinstance(digest,str) or len(digest)!=64
                or any(c not in "0123456789abcdef" for c in digest)):
            raise ValueError("Invalid retained event digest")
        if not (_instant(command["observedAt"])<=_instant(state["lastEventAt"])
                <=_instant(state["lastObservedAt"])):
            raise ValueError("Invalid retained event clock")
    if _instant(state["lastObservedAt"])<_instant(command["observedAt"]):
        raise ValueError("Invalid retained observation clock")

def _result(action,state):
    return {"action":action,"state":_seal(state),"remoteEffectVerified":False,
            "dispatchAuthorized":False}

def start_stream(command,*,stream_id,protocol,authenticated,authorized,observed_at):
    """Classify a proposed new stream, without negotiating a real socket."""
    _validate_command(command)
    if not _opaque(stream_id):
        raise ValueError("Invalid stream identifier")
    allowed=_allowed(authorized,authenticated)
    now=None if observed_at is None else _instant(observed_at)
    start=_instant(command["observedAt"])
    ready=(allowed and protocol==PROTOCOL and now is not None
           and start<=now<_instant(command["expiresAt"]))
    last=now.isoformat() if now is not None and now>=start else command["observedAt"]
    return _seal({"state":"OPEN" if ready else "BLOCKED","streamId":stream_id,
                  "protocol":PROTOCOL,"commandId":command["commandId"],
                  "handoffSha256":command["handoffSha256"],"sequence":0,
                  "lastEventSha256":None,"lastEventAt":None,"lastObservedAt":last})

def observe_event(state,command,event,*,authenticated,authorized,observed_at):
    """Only advance on the next correlated event, never infer remote success."""
    _validate_state(state,command)
    allowed=_allowed(authorized,authenticated)
    if not allowed or observed_at is None:
        return _result("BLOCKED",dict(state,state="BLOCKED"))
    now=_instant(observed_at)
    def fallback():
        return _result("POLL_RECONCILE",dict(state,state="POLL"))
    if state["state"]=="BLOCKED":
        return _result("BLOCKED",state)
    if state["state"]!="OPEN":
        return fallback()
    if now<_instant(state["lastObservedAt"]) or now>=_instant(command["expiresAt"]):
        return fallback()
    _shape(event,_EVENT_FIELDS)
    if (type(event["sequence"]) is not int or not 1<=event["sequence"]<=_MAX_SEQUENCE
            or not _opaque(event["evidenceId"]) or event["kind"] not in _KINDS):
        raise ValueError("Invalid bounded event metadata")
    if (event["protocol"]!=PROTOCOL or event["streamId"]!=state["streamId"]
            or any(event[k]!=command[k] for k in _BIND)):
        return fallback()
    at=_instant(event["observedAt"])
    if not _instant(command["observedAt"])<=at<=now:
        return fallback()
    digest=_hash(event)
    sequence=event["sequence"]
    if sequence==state["sequence"]:
        if digest==state["lastEventSha256"]:
            return _result("DUPLICATE",dict(state,lastObservedAt=now.isoformat()))
        return fallback()
    if sequence!=state["sequence"]+1 or (state["lastEventAt"] is not None
                                         and at<_instant(state["lastEventAt"])):
        return fallback()
    terminal=event["kind"]!="RUNNING"
    next_state=dict(state,state="POLL" if terminal else "OPEN",sequence=sequence,
                    lastEventSha256=digest,lastEventAt=at.isoformat(),
                    lastObservedAt=now.isoformat())
    return _result("POLL_VERIFY" if terminal else "OBSERVED",next_state)

def disconnect(state,command,*,authenticated,authorized):
    """Retain cursor after disconnect; poll only under separate authorization."""
    _validate_state(state,command)
    if not _allowed(authorized,authenticated) or state["state"]=="BLOCKED":
        return _result("BLOCKED",dict(state,state="BLOCKED"))
    return _result("POLL_RECONCILE",dict(state,state="POLL"))
