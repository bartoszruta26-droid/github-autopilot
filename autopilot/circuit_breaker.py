"""Advisory scoped circuit breaker for observed integration failures.

No timer, network, automatic retry, authorization or shared host state.
A caller persists the private snapshot and independently verifies observations.
"""
from datetime import timedelta
from autopilot.time_budget import _instant
from autopilot.initialization import _key
from autopilot.concurrency import validate_session_id

_FIELDS = {"sessionId", "provider", "scopeId", "state", "failures",
           "lastObservedAt", "retryAt", "lastEventId", "seenEventIds"}
_MAX_EVENTS = 4096
_TRANSIENT = {"TRANSIENT", "TIMEOUT", "RATE_LIMIT"}


def _identity(value):
    validate_session_id(value)
    return value


def inspect_breaker(*, session_id, provider, scope_id, observed_at,
                    authorized, snapshot=None, event=None, event_id=None,
                    retry_after_seconds=None, probe=False):
    """Return one advisory decision and the next scope-bound snapshot.

    Only actual, distinct completed observations count as failures. An open
    breaker permits a safe read probe, never a write. Permission denials are
    not retried. Retry-After embargoes apply to all calls to this scope.
    """
    if any(type(x) is not bool for x in (authorized, probe)):
        raise ValueError("Explicit authorization and probe observation required")
    if not authorized:
        raise PermissionError("Circuit inspection not authorized")
    identity = {"sessionId": _identity(session_id), "provider": _key(provider),
                "scopeId": _identity(scope_id)}
    if (event is None) != (event_id is None):
        raise ValueError("Observation identity and result must be paired")
    if event not in (None, "SUCCESS", "TRANSIENT", "TIMEOUT", "RATE_LIMIT", "ACCESS_DENIED"):
        raise ValueError("Invalid observed outcome")
    if event_id is not None:
        _identity(event_id)
    if retry_after_seconds is not None and (event != "RATE_LIMIT"
            or type(retry_after_seconds) is not int or not 1 <= retry_after_seconds <= 86400):
        raise ValueError("Invalid observed Retry-After")
    if snapshot is not None:
        if (not isinstance(snapshot, dict) or set(snapshot) != _FIELDS
                or any(snapshot[k] != v for k,v in identity.items())
                or snapshot["state"] not in {"CLOSED","OPEN","DENIED","EMBARGO_UNKNOWN"}
                or type(snapshot["failures"]) is not int or not 0 <= snapshot["failures"] <= 3):
            raise ValueError("Invalid circuit snapshot")
        previous = _instant(snapshot["lastObservedAt"])
        retry = None if snapshot["retryAt"] is None else _instant(snapshot["retryAt"])
        if (snapshot["state"] == "OPEN") != (retry is not None):
            raise ValueError("Inconsistent circuit retry instant")
        seen = snapshot["seenEventIds"]
        if (not isinstance(seen, list) or len(seen) > _MAX_EVENTS
                or len(set(_identity(e) for e in seen)) != len(seen)
                or snapshot["lastEventId"] != (seen[-1] if seen else None)):
            raise ValueError("Invalid circuit event history")
    else:
        previous = retry = None
    # Detach the mutable event history even when the clock observation is unusable.
    row = None if snapshot is None else {**snapshot, "seenEventIds": list(seen)}

    def output(action, row):
        return {"action": action, "snapshot": row}

    if observed_at is None:
        return output("OBSERVE_CLOCK", row)
    now = _instant(observed_at)
    if previous is not None and now < previous:
        return output("CLOCK_REGRESSED", row)
    if row is None:
        row = {**identity, "state": "CLOSED", "failures": 0, "retryAt": None,
               "lastEventId": None, "seenEventIds": []}
    row["lastObservedAt"] = now.isoformat()
    state = row["state"]
    if state == "DENIED":
        return output("REVIEW_AUTHORIZATION",row)
    if event == "ACCESS_DENIED" and event_id not in row["seenEventIds"]:
        # An independently observed denial also applies during a rate-limit wait.
        # DENIED is terminal, so retaining the newest receipt at capacity is safe.
        if len(row["seenEventIds"]) == _MAX_EVENTS:
            row["seenEventIds"].pop(0)
        row["seenEventIds"].append(event_id)
        row.update(state="DENIED", retryAt=None, lastEventId=event_id)
        return output("REVIEW_AUTHORIZATION", row)
    if state == "EMBARGO_UNKNOWN":
        # A later independently observed rate-limit receipt can establish the embargo.
        if event != "RATE_LIMIT" or retry_after_seconds is None or event_id in row["seenEventIds"]:
            return output("OBSERVE_RETRY_AFTER",row)
    elif state == "OPEN":
        if now < retry:
            return output("WAIT_RETRY_AFTER",row)
        if event is not None and not probe:
            raise ValueError("Only a safe read probe may resolve open circuit")
    if event_id is not None and event_id not in row["seenEventIds"]:
        if len(row["seenEventIds"]) >= _MAX_EVENTS:
            return output("REVIEW_EVENT_HISTORY",row)
        row["seenEventIds"].append(event_id)
        row["lastEventId"] = event_id
        if event == "SUCCESS":
            row.update(state="CLOSED",failures=0,retryAt=None)
        elif event in _TRANSIENT:
            row["failures"] = min(3,row["failures"]+1)
            if event == "RATE_LIMIT" and retry_after_seconds is None:
                row.update(state="EMBARGO_UNKNOWN",retryAt=None)
                return output("OBSERVE_RETRY_AFTER",row)
            # A failed half-open probe must reopen the circuit even when a
            # prior rate limit opened it before the three-failure threshold.
            if event == "RATE_LIMIT" or row["failures"] == 3 or state == "OPEN":
                delay = retry_after_seconds if event == "RATE_LIMIT" else 60
                try:
                    retry_at = now + timedelta(seconds=delay)
                except OverflowError:
                    # An unrepresentable retry must not lose the embargo.
                    row.update(state="EMBARGO_UNKNOWN", retryAt=None)
                    return output("OBSERVE_RETRY_AFTER", row)
                row.update(state="OPEN", retryAt=retry_at.isoformat())
                return output("WAIT_RETRY_AFTER" if event == "RATE_LIMIT" else "ISOLATE_PROVIDER",row)
    if row["state"] == "OPEN":
        return output("SAFE_READ_PROBE",row)
    return output("AVAILABLE_FOR_POLICY_CHECK",row)
