"""AP-038 local, bounded application event correlation.

The authenticated caller observes negotiation, clock, authorization and events.
No socket, connection, retry, polling request or execution is performed here.
Keep the original handoff and latest stream state in trusted caller storage.
"""
import json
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
    _validate_event(event)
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


MAX_EVENT_BYTES=8192

def _validate_event(event):
    _shape(event,_EVENT_FIELDS)
    if (type(event["sequence"]) is not int or not 1<=event["sequence"]<=_MAX_SEQUENCE
            or any(not _opaque(event[k]) or any(0xD800<=ord(c)<=0xDFFF for c in event[k])
                   for k in _EVENT_FIELDS-{"sequence"})
            or event["kind"] not in _KINDS):
        raise ValueError("Invalid bounded event metadata")
    _instant(event["observedAt"])

def _unique_pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("Duplicate event JSON key")
        result[key]=value
    return result

def _no_number(value):
    raise ValueError("Event frame requires integer sequence only")

def _bounded_integer(value):
    if len(value)>16:
        raise ValueError("Event integer exceeds bound")
    number=int(value)
    if not 0<=number<=_MAX_SEQUENCE:
        raise ValueError("Event integer exceeds bound")
    return number

def _decode_object(raw):
    """Shared bounded JSON decoder for event and resume frames."""
    if type(raw) is not bytes or not 1<=len(raw)<=MAX_EVENT_BYTES:
        raise ValueError("Invalid event frame byte size or type")
    try:
        event=json.loads(raw.decode("utf-8"),object_pairs_hook=_unique_pairs,
                         parse_constant=_no_number,parse_float=_no_number,
                         parse_int=_bounded_integer)
    except (UnicodeError,RecursionError) as exc:
        raise ValueError("Invalid event frame encoding or nesting") from exc
    if not isinstance(event,dict):
        raise ValueError("Expected object frame")
    return event

def decode_event_frame(raw):
    """Decode one complete bounded UTF-8 JSON event frame."""
    event=_decode_object(raw)
    _validate_event(event)
    return event

def observe_frame(state,command,raw,*,authenticated,authorized,observed_at):
    """Validate a frame and reuse the exact event correlation policy.

    Malformed frames raise ValueError without advancing the cursor. The
    transport owner must close the failed stream and retain reconciliation
    state; this function never opens a socket or retries.
    """
    _validate_state(state,command)
    if not _allowed(authorized,authenticated) or observed_at is None:
        return _result("BLOCKED",dict(state,state="BLOCKED"))
    event=decode_event_frame(raw)
    return observe_event(state,command,event,authenticated=authenticated,
                         authorized=authorized,observed_at=observed_at)


_ACK_FIELDS={"streamId","commandId","handoffSha256","sequence","lastEventSha256",
             "protocol","evidenceId","observedAt","disconnectRevision"}

def _hex_digest(value):
    return isinstance(value,str) and len(value)==64 and all(c in "0123456789abcdef" for c in value)

def decode_resume_ack_frame(raw):
    """Strict bounded resume ACK; correlation and CAS are separate checks."""
    ack=_decode_object(raw)
    _shape(ack,_ACK_FIELDS)
    if (type(ack["sequence"]) is not int or not 0<=ack["sequence"]<=_MAX_SEQUENCE
            or type(ack["disconnectRevision"]) is not int
            or not 1<=ack["disconnectRevision"]<=_MAX_SEQUENCE
            or ack["protocol"]!=PROTOCOL
            or not _hex_digest(ack["commandId"]) or not _hex_digest(ack["handoffSha256"])
            or any(not _opaque(ack[k]) or any(0xD800<=ord(c)<=0xDFFF for c in ack[k])
                   for k in ("streamId","evidenceId","observedAt"))):
        raise ValueError("Invalid bounded resume acknowledgement")
    if (ack["sequence"]==0 and ack["lastEventSha256"] is not None
            or ack["sequence"]>0 and not _hex_digest(ack["lastEventSha256"])):
        raise ValueError("Invalid resume cursor digest")
    _instant(ack["observedAt"])
    return ack
