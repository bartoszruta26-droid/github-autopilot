"""Julia -> AutoPilot -> Work protocol, independent of host transport.

Functions produce proposed checkpoint transitions, never launch an agent.
Persist each dispatch intent with a CAS guard before calling an authorized
host adapter. A pending intent is reconciled, never dispatched twice.
"""
import re
from copy import deepcopy
from autopilot.concurrency import validate_session_id

IDENTITY = ("orderId", "sessionId", "taskId", "operationKey", "repository",
            "branch", "head", "revision")
STATES = {"RECEIVED", "HANDOFF_READY", "AWAIT_PLATFORM_CONFIRMATION",
          "DISPATCH_PENDING", "RUNNING", "VERIFY_PENDING", "VERIFIED",
          "FAILED", "BLOCKED"}
MAX_ATTEMPTS = 3

def _label(value):
    return (isinstance(value, str) and bool(value.strip()) and len(value) <= 4096
            and not any(ord(c) < 32 or ord(c) == 127 for c in value))

def _sha(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}", value) is not None

def _bools(*values):
    if any(type(x) is not bool for x in values):
        raise ValueError("Explicit boolean observations required")

def _validate_identity(order):
    if not isinstance(order, dict):
        raise ValueError("Invalid order")
    validate_session_id(order.get("sessionId"))
    if not all(_label(order.get(k)) for k in IDENTITY if k not in ("revision", "head")):
        raise ValueError("Invalid identity")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", order["repository"]):
        raise ValueError("Invalid repository")
    if not _sha(order.get("head")) or type(order.get("revision")) is not int or order["revision"] < 0:
        raise ValueError("Invalid revision or head")
    criteria = order.get("criteria")
    if not _label(order.get("scope")) or not isinstance(criteria, list) or not criteria or not all(_label(c) for c in criteria):
        raise ValueError("Explicit scope and criteria required")

def _packet(packet):
    _validate_identity(packet)
    if packet.get("state") not in STATES:
        raise ValueError("Invalid state")
    n = packet.get("attempts")
    if type(n) is not int or not 0 <= n <= MAX_ATTEMPTS:
        raise ValueError("Invalid attempt count")
    state = packet["state"]
    route = packet.get("route")
    wid = packet.get("workId")
    result = packet.get("resultHead")
    routes = {"NATIVE_WORK", "JULIA_DELEGATION"}
    bound = {"RUNNING", "VERIFY_PENDING", "VERIFIED", "FAILED"}
    if state in bound:
        if not _label(wid) or n < 1 or route not in routes:
            raise ValueError("Invalid bound Work state")
    elif wid is not None:
        raise ValueError("Unexpected Work ID")
    if state == "DISPATCH_PENDING" and (n < 1 or route not in routes):
        raise ValueError("Missing dispatch intent")
    if state == "AWAIT_PLATFORM_CONFIRMATION" and (route not in routes or n >= MAX_ATTEMPTS):
        raise ValueError("Invalid confirmation state")
    if state in {"RECEIVED", "HANDOFF_READY"} and route is not None:
        raise ValueError("Unexpected route before dispatch")
    if state == "RECEIVED" and n != 0:
        raise ValueError("New order has previous attempts")
    if state in {"VERIFY_PENDING", "VERIFIED"}:
        if not _sha(result):
            raise ValueError("Missing result SHA")
    elif result is not None:
        raise ValueError("Unexpected result SHA")
    return deepcopy(packet)

def julia_gateway(order, *, authorized):
    """Accept an externally authenticated, scoped order; caller checks authority."""
    _bools(authorized)
    if not authorized:
        raise PermissionError("Order not authorized")
    _validate_identity(order)
    p = {k: deepcopy(order[k]) for k in (*IDENTITY, "scope", "criteria")}
    return dict(p, state="RECEIVED", attempts=0, route=None, workId=None,
                resultHead=None)

def work_orchestrator(packet):
    """Produce a ready handoff; preserve pending or terminal state."""
    p = _packet(packet)
    if p["state"] == "RECEIVED":
        p["state"] = "HANDOFF_READY"
    return p

def work_dispatcher(packet, *, authorized, native_available, julia_available,
                    confirmation_required):
    """Reserve a dispatch intent; caller must persist it before host invocation."""
    _bools(authorized, native_available, julia_available, confirmation_required)
    p = _packet(packet)
    if p["state"] not in {"HANDOFF_READY", "AWAIT_PLATFORM_CONFIRMATION"}:
        return p
    if not authorized or p["attempts"] >= MAX_ATTEMPTS:
        p["state"] = "BLOCKED"
        return p
    route = "NATIVE_WORK" if native_available else "JULIA_DELEGATION" if julia_available else None
    if route is None:
        p.update(state="HANDOFF_READY", route=None)
    elif confirmation_required:
        p.update(state="AWAIT_PLATFORM_CONFIRMATION", route=route)
    else:
        p.update(state="DISPATCH_PENDING", route=route, attempts=p["attempts"]+1)
    return p

def work_monitor(packet, observation):
    """Apply a correlated host observation, never independently certify it.

    Caller authenticates observations; only verify_work_evidence can produce
    VERIFIED. This function does not fetch external evidence.
    """
    p = _packet(packet)
    if p["state"] not in {"DISPATCH_PENDING", "RUNNING", "VERIFY_PENDING"}:
        return p
    if not isinstance(observation, dict) or any(observation.get(k) != p[k] for k in IDENTITY):
        return p
    if (type(observation.get("revision")) is not int
            or type(observation.get("attempt")) is not int
            or observation["attempt"] != p["attempts"]):
        return p
    wid = observation.get("workId")
    if not _label(wid) or (p["workId"] is not None and p["workId"] != wid):
        return p
    status = observation.get("status")
    if status == "RUNNING" and p["state"] != "VERIFY_PENDING":
        p.update(state="RUNNING", workId=wid)
    elif status == "FAILED" and p["state"] != "VERIFY_PENDING":
        p.update(state="FAILED", workId=wid)
    elif status == "SUCCEEDED" and _sha(observation.get("resultHead")):
        result = observation["resultHead"]
        if p["state"] == "VERIFY_PENDING" and p["resultHead"] != result:
            return p
        p.update(state="VERIFY_PENDING", workId=wid, resultHead=result)
    return p

def work_recovery(packet, *, effect, authorized):
    """Retry only an unbound dispatch after authoritative absence of its effect.

    Unknown effects, accepted Work IDs and terminal outcomes are reconciled
    externally. Preserve operationKey and total attempts across recovery.
    """
    _bools(authorized)
    if effect not in ("ABSENT", "PRESENT", "UNKNOWN"):
        raise ValueError("Invalid effect observation")
    p = _packet(packet)
    if p["state"] != "DISPATCH_PENDING" or p["workId"] is not None:
        return p
    if not authorized or effect != "ABSENT":
        return p
    p.update(state="BLOCKED" if p["attempts"] >= MAX_ATTEMPTS else "HANDOFF_READY",
             route=None)
    return p
