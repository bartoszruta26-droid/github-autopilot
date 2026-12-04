"""Wall-clock budget observations for an authorized run, not a host timer."""
from datetime import datetime, timedelta, timezone
import math
import re

MAX_SECONDS = 86400
_FIELDS = {"startedAt", "deadlineAt", "lastObservedAt"}
_ISO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])")


def _instant(value):
    if not isinstance(value, str) or not _ISO.fullmatch(value):
        raise ValueError("Expected offset-aware ISO 8601 timestamp")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise ValueError("Invalid clock observation") from exc


def validate_budget(budget):
    if not isinstance(budget, dict) or set(budget) != _FIELDS:
        raise ValueError("Invalid saved time budget")
    start, deadline, last = (_instant(budget[k]) for k in
                             ("startedAt", "deadlineAt", "lastObservedAt"))
    if not 0 < (deadline - start).total_seconds() <= MAX_SECONDS or last < start:
        raise ValueError("Invalid budget interval or last observation")
    return True


def start_budget(observed_at, *, minutes=None, until=None):
    """Start only on a fresh observed clock; duration and deadline are exclusive."""
    start = _instant(observed_at)
    if (minutes is None) == (until is None):
        raise ValueError("Specify exactly one time bound")
    if minutes is not None:
        if type(minutes) is not int or not 1 <= minutes <= 1440:
            raise ValueError("Expected 1–1440 whole minutes")
        deadline = start + timedelta(minutes=minutes)
    else:
        deadline = _instant(until)
    budget = {"startedAt": start.isoformat(), "deadlineAt": deadline.isoformat(),
              "lastObservedAt": start.isoformat()}
    validate_budget(budget)
    return budget


def observe_budget(budget, observed_at, *, reserve_seconds=0):
    """Check time before work; caller obtains actual fresh clock observations.

    Reserve is an optional estimated drain window, not extra authorized time.
    No sleep, waiting, background execution, cancellation or clock API here.
    """
    validate_budget(budget)
    if type(reserve_seconds) is not int or not 0 <= reserve_seconds <= MAX_SECONDS:
        raise ValueError("Invalid reserve")
    start, deadline, last = (_instant(budget[k]) for k in
                             ("startedAt", "deadlineAt", "lastObservedAt"))
    current = None if observed_at is None else _instant(observed_at)
    updated = dict(budget)
    if current is None or current < last:
        state = "OBSERVE_CLOCK" if current is None else "CLOCK_REGRESSED"
        # Never interpret a missing or regressing clock as extra time.
        return {"state": state, "budget": updated, "elapsedSeconds": None,
                "remainingSeconds": None, "overrunSeconds": None}
    updated["lastObservedAt"] = current.isoformat()
    remaining = (deadline - current).total_seconds()
    state = "TIME_END" if remaining <= 0 else ("DRAIN" if remaining <= reserve_seconds else "RUNNING")
    return {"state": state, "budget": updated,
            "elapsedSeconds": math.floor((current - start).total_seconds()),
            "remainingSeconds": max(0, math.floor(remaining)),
            "overrunSeconds": max(0, math.ceil(-remaining))}


def validate_retry_after(hold):
    """Validate a retained GitHub provider hold, not a local sleep timer."""
    if not isinstance(hold, dict) or set(hold) != {"observedAt", "notBefore", "evidenceId"}:
        raise ValueError("Invalid persisted Retry-After observation")
    start, end = (_instant(hold[k]) for k in ("observedAt", "notBefore"))
    evidence = hold["evidenceId"]
    if (end < start or not isinstance(evidence, str) or not evidence.strip()
            or len(evidence) > 256 or any(ord(c) < 32 or ord(c) == 127 for c in evidence)):
        raise ValueError("Invalid Retry-After interval or evidence identity")
    return True


def observe_retry_after(hold, observed_at):
    """Return a gate action or None once the actual observed hold elapsed."""
    validate_retry_after(hold)
    if observed_at is None:
        return "OBSERVE_CLOCK"
    now = _instant(observed_at)
    if now < _instant(hold["observedAt"]):
        return "CLOCK_REGRESSED"
    if now < _instant(hold["notBefore"]):
        return "WAIT_RETRY_AFTER"
    return None


def validate_retry_history(previous, current):
    """Retain the watermark even after expiry; new observations cannot shorten it."""
    if previous is None:
        if current is not None:
            validate_retry_after(current)
        return
    validate_retry_after(previous)
    if current is None:
        raise ValueError("Existing Retry-After watermark cannot disappear")
    validate_retry_after(current)
    if (_instant(current["observedAt"]) < _instant(previous["observedAt"])
            or _instant(current["notBefore"]) < _instant(previous["notBefore"])):
        raise ValueError("Retry-After watermark cannot regress or shorten")
    if current["evidenceId"] == previous["evidenceId"] and any(
            _instant(current[k]) != _instant(previous[k]) for k in ("observedAt", "notBefore")):
        raise ValueError("Existing Retry-After evidence cannot change")


def make_retry_after(observed_at, delay_seconds, evidence_id):
    """Convert an observed numeric Retry-After into a serializable UTC interval."""
    if type(delay_seconds) is not int or delay_seconds < 0:
        raise ValueError("Expected observed nonnegative Retry-After seconds")
    start = _instant(observed_at)
    try:
        end = start + timedelta(seconds=delay_seconds)
    except OverflowError as exc:
        raise ValueError("Unrepresentable Retry-After deadline; do not retry") from exc
    hold = {"observedAt": start.isoformat(), "notBefore": end.isoformat(),
            "evidenceId": evidence_id}
    validate_retry_after(hold)
    return hold
