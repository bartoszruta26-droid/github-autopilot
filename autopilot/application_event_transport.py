"""Optional bounded receive adapter for an already authorized WSS connection.

No endpoint selection, connection creation, outbound commands, background work,
or automatic reconnect. Caller owns the connection, verified application
identity, fresh authorization observations, clock, pin and original handoff.
"""
import asyncio
import hashlib
import hmac
import math
import re
import ssl
from autopilot.application_ledger import ApplicationLedger, LedgerConflict
from autopilot.application_registry import _validate_command
from autopilot.application_events import MAX_EVENT_BYTES, decode_resume_ack_frame
from autopilot.time_budget import _instant

WIRE_PROTOCOL="apapp-event.v1"

def _blocked():
    return {"action":"BLOCKED","remoteEffectVerified":False,
            "dispatchAuthorized":False,"frames":0}

def _tls_matches(connection,pin):
    if connection.subprotocol!=WIRE_PROTOCOL:
        return False
    tls=connection.transport.get_extra_info("ssl_object")
    if (tls is None or tls.context.verify_mode!=ssl.CERT_REQUIRED
            or not tls.context.check_hostname or tls.version() not in ("TLSv1.2","TLSv1.3")):
        return False
    der=tls.getpeercert(binary_form=True)
    if not der or not hmac.compare_digest(hashlib.sha256(der).hexdigest(),pin):
        return False
    # Require bounded incoming buffers at the actual connection, not just
    # after decoding a complete message. The caller must disable compression.
    # websockets 16 separates the whole-message limit from the fragment limit.
    protocol = connection.protocol
    size = getattr(protocol, "max_message_size", getattr(protocol, "max_size", None))
    # Version 16 also exposes the queue watermarks as separate attributes.
    if hasattr(connection, "max_queue_high"):
        high = connection.max_queue_high
    else:
        queue = getattr(connection, "max_queue", None)
        high = queue[0] if isinstance(queue, tuple) and queue else queue
    return (type(size) is int and 0<size<=MAX_EVENT_BYTES
            and type(high) is int and 0<high<=16
            and not connection.protocol.extensions)

async def consume_event_connection(ledger,command,connection,*,expected_revision,
                                   clock,authorization,peer_certificate_sha256,
                                   max_frames=16,budget_seconds=10):
    """Receive a finite batch into the existing transactional cursor.

    The monotonic budget bounds socket receive waits, not filesystem or caller
    observation latency. Authorization is checked before and after each receive.
    Only normal observed closure is eligible for the separate resume protocol;
    timeout and protocol/network errors persist polling without eligibility.
    The caller closes the socket and separately authorizes polling/reconnect.
    """
    from websockets.asyncio.client import ClientConnection
    from websockets.exceptions import ConnectionClosed,ConnectionClosedOK,ConcurrencyError
    _validate_command(command)
    if (not isinstance(ledger,ApplicationLedger) or not isinstance(connection,ClientConnection)
            or type(expected_revision) is not int or not 0<=expected_revision<2**53-1
            or type(max_frames) is not int or not 1<=max_frames<=64
            or type(budget_seconds) not in (int,float) or not math.isfinite(budget_seconds)
            or not 0.05<=budget_seconds<=30
            or not isinstance(peer_certificate_sha256,str)
            or not re.fullmatch(r"[a-f0-9]{64}",peer_certificate_sha256)
            or not callable(clock) or not callable(authorization)):
        raise ValueError("Invalid bounded receive configuration")
    if not _tls_matches(connection,peer_certificate_sha256):
        return _blocked()
    def observe():
        auth=authorization()
        if (not isinstance(auth,tuple) or len(auth)!=2 or any(type(x) is not bool for x in auth)):
            raise ValueError("Expected explicit authorization/authentication pair")
        at=clock()
        return dict(authorized=auth[0],authenticated=auth[1],observed_at=at)
    def allowed(auth):
        return auth["authorized"] and auth["authenticated"] and auth["observed_at"] is not None
    auth=observe()
    if not allowed(auth):
        return _blocked()
    retained=ledger.event_cursor(command,**auth)
    if retained["action"]!="RECORDED":
        return dict(retained,frames=0)
    if retained["revision"]!=expected_revision:
        raise LedgerConflict("Stale receive revision")
    if retained["state"]["state"]!="OPEN":
        return dict(retained,action="POLL_RECONCILE",frames=0)
    loop=asyncio.get_running_loop()
    deadline=loop.time()+budget_seconds
    revision=expected_revision
    frames=0
    last=retained
    def fallback(observation,closed=False):
        if not allowed(observation):
            return dict(_blocked(),frames=frames)
        result=ledger.disconnect_event_cursor(command,expected_revision=revision,
                       connection_closed=closed,**observation)
        return dict(result,frames=frames)
    while frames<max_frames:
        remaining=min(deadline-loop.time(),
                      (_instant(command["expiresAt"])-_instant(auth["observed_at"])).total_seconds())
        if remaining<=0:
            return fallback(auth)
        try:
            raw=await asyncio.wait_for(connection.recv(),remaining)
        except ConnectionClosedOK:
            return fallback(observe(),closed=True)
        except (ConnectionClosed,TimeoutError,ConcurrencyError,OSError):
            return fallback(observe())
        auth=observe()
        if not allowed(auth):
            return dict(_blocked(),frames=frames)
        if loop.time()>=deadline:
            return fallback(auth)
        last=ledger.advance_event_cursor(command,raw,expected_revision=revision,**auth)
        frames+=1
        if last["action"] not in ("OBSERVED","DUPLICATE"):
            return dict(last,frames=frames)
        revision=last["revision"]
    return dict(last,action="BATCH_LIMIT",frames=frames)


async def receive_resume_ack(ledger,command,connection,*,expected_revision,
                             previous_connection_closed,clock,authorization,
                             peer_certificate_sha256,budget_seconds=5):
    """Receive one correlated ACK on an already authenticated pinned WSS socket.

    The caller actually observes prior closure, selects and authorizes the new
    connection, and owns its cleanup. No outbound traffic or retry is initiated.
    A bad/absent acknowledgement retains the prior polling state.
    """
    from websockets.asyncio.client import ClientConnection
    from websockets.exceptions import ConnectionClosed,ConcurrencyError
    _validate_command(command)
    if (not isinstance(ledger,ApplicationLedger) or not isinstance(connection,ClientConnection)
            or type(expected_revision) is not int or not 0<=expected_revision<2**53-1
            or type(previous_connection_closed) is not bool
            or type(budget_seconds) not in (int,float) or not math.isfinite(budget_seconds)
            or not 0.05<=budget_seconds<=30
            or not isinstance(peer_certificate_sha256,str)
            or not re.fullmatch(r"[a-f0-9]{64}",peer_certificate_sha256)
            or not callable(clock) or not callable(authorization)):
        raise ValueError("Invalid bounded resume configuration")
    if not previous_connection_closed or not _tls_matches(connection,peer_certificate_sha256):
        return _blocked()
    def observe():
        auth=authorization()
        if (not isinstance(auth,tuple) or len(auth)!=2 or any(type(x) is not bool for x in auth)):
            raise ValueError("Expected explicit authorization/authentication pair")
        return dict(authorized=auth[0],authenticated=auth[1],observed_at=clock())
    def current(auth):
        if not auth["authorized"] or not auth["authenticated"] or auth["observed_at"] is None:
            return False
        return _instant(command["observedAt"])<=_instant(auth["observed_at"])<_instant(command["expiresAt"])
    auth=observe()
    if not current(auth):
        return _blocked()
    retained=ledger.event_cursor(command,**auth)
    if retained["action"]!="RECORDED":
        return dict(retained,frames=0)
    if retained["revision"]!=expected_revision:
        raise LedgerConflict("Stale resume revision")
    def poll(frames):
        return dict(retained,action="POLL_RECONCILE",frames=frames)
    if retained["state"]["state"]!="POLL" or not retained["resumeEligible"]:
        return poll(0)
    remaining=min(budget_seconds,(_instant(command["expiresAt"])-_instant(auth["observed_at"])).total_seconds())
    loop=asyncio.get_running_loop()
    deadline=loop.time()+remaining
    try:
        raw=await asyncio.wait_for(connection.recv(),remaining)
    except (ConnectionClosed,TimeoutError,ConcurrencyError,OSError):
        # Do not expose retained state after authorization may have changed.
        return poll(0) if current(observe()) else _blocked()
    auth=observe()
    if not current(auth):
        return _blocked()
    if loop.time()>=deadline:
        return poll(1)
    try:
        ack=decode_resume_ack_frame(raw)
    except ValueError:
        return poll(1)
    result=ledger.resume_event_cursor(command,ack,expected_revision=expected_revision,
              previous_connection_closed=previous_connection_closed,**auth)
    return dict(result,frames=1)
