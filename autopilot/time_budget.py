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


def _validated_budget_instants(budget):
    if not isinstance(budget, dict) or set(budget) != _FIELDS:
        raise ValueError("Invalid saved time budget")
    start, deadline, last = (_instant(budget[k]) for k in
                             ("startedAt", "deadlineAt", "lastObservedAt"))
    return _validate_interval(start, deadline, last)


def _validate_interval(start, deadline, last):
    if not 0 < (deadline - start).total_seconds() <= MAX_SECONDS or last < start:
        raise ValueError("Invalid budget interval or last observation")
    return start, deadline, last


def validate_budget(budget):
    _validated_budget_instants(budget)
    return True


def _validate_minutes(minutes):
    if type(minutes) is not int or not 1 <= minutes <= 1440:
        raise ValueError("Expected 1–1440 whole minutes")


def start_budget(observed_at, *, minutes=None, until=None):
    """Start only on a fresh observed clock; duration and deadline are exclusive."""
    budget, _ = _start_budget_from_instant(_instant(observed_at), minutes=minutes, until=until)
    return budget


def _start_budget_from_instant(start, *, minutes, until):
    if (minutes is None) == (until is None):
        raise ValueError("Specify exactly one time bound")
    if minutes is not None:
        _validate_minutes(minutes)
        try:
            deadline = start + timedelta(minutes=minutes)
        except OverflowError as exc:
            raise ValueError("Unrepresentable command deadline; do not start") from exc
    else:
        deadline = _instant(until)
    budget = {"startedAt": start.isoformat(), "deadlineAt": deadline.isoformat(),
              "lastObservedAt": start.isoformat()}
    return budget, _validate_interval(start, deadline, start)


def observe_budget(budget, observed_at, *, reserve_seconds=0):
    """Check time before work; caller obtains actual fresh clock observations.

    Reserve is an optional estimated drain window, not extra authorized time.
    No sleep, waiting, background execution, cancellation or clock API here.
    """
    return _observe_validated_budget(budget, _validated_budget_instants(budget), observed_at,
                                     reserve_seconds=reserve_seconds)


def _observe_validated_budget(budget, instants, observed_at, *, reserve_seconds=0):
    if type(reserve_seconds) is not int or not 0 <= reserve_seconds <= MAX_SECONDS:
        raise ValueError("Invalid reserve")
    current = None if observed_at is None else _instant(observed_at)
    return _budget_observation_from_instants(budget, instants, current, reserve_seconds=reserve_seconds)


def _budget_observation_from_instants(budget, instants, current, *, reserve_seconds=0):
    """Use already validated UTC evidence and reserve; no timestamp reparsing."""
    start, deadline, last = instants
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


DEFAULT_COMMAND_MINUTES = 45
DEFAULT_COMMIT_SECONDS = 480


def command_budget(observed_at, *, command_started_at=None, saved_budget=None,
                   minutes=None, until=None, count_only=False):
    """Resolve the default run policy from real observations, not a host timer.

    command_started_at must be a trusted host receipt time. If unavailable,
    the first clock observation is explicitly a proxy, not the receipt time.
    Resume preserves the original deadline and rejects competing overrides.
    """
    if type(count_only) is not bool:
        raise ValueError("Explicit count-only preference required")
    if count_only:
        if saved_budget is not None or minutes is not None or until is not None:
            raise ValueError("Count-only cannot erase or override a timed budget")
        return {"state": "COUNT", "budget": None, "startSource": None}
    if saved_budget is not None:
        instants = _validated_budget_instants(saved_budget)
        if minutes is not None or until is not None:
            raise ValueError("Resume must preserve the original deadline")
        if command_started_at is not None and _instant(command_started_at) != instants[0]:
            raise ValueError("Resume command identity disagrees with saved start")
        return {**_observe_validated_budget(saved_budget, instants, observed_at), "startSource": "SAVED"}
    if minutes is not None and until is not None:
        raise ValueError("Specify only one explicit time bound")
    start = command_started_at if command_started_at is not None else observed_at
    if start is None:
        # Missing clock data must not hide an invalid requested time option.
        if minutes is not None:
            _validate_minutes(minutes)
        elif until is not None:
            _instant(until)
        return {"state": "OBSERVE_CLOCK", "budget": None, "startSource": None,
                "elapsedSeconds": None, "remainingSeconds": None, "overrunSeconds": None}
    source = "COMMAND_RECEIPT" if command_started_at is not None else "FIRST_OBSERVATION"
    instant = _instant(start)
    budget, instants = _start_budget_from_instant(
        instant, minutes=(DEFAULT_COMMAND_MINUTES if minutes is None and until is None else minutes),
        until=until,
    )
    if command_started_at is None:
        current = instant  # The first available observation is already parsed.
    else:
        current = None if observed_at is None else _instant(observed_at)
    return {**_budget_observation_from_instants(budget, instants, current), "startSource": source}


def commit_admission(budget, observed_at, *, estimated_seconds=None,
                     reserve_seconds=0, per_commit_seconds=DEFAULT_COMMIT_SECONDS):
    """Advisory budget for a new commit; never starts or cancels an operation."""
    if type(per_commit_seconds) is not int or not 1 <= per_commit_seconds <= MAX_SECONDS:
        raise ValueError("Invalid per-commit budget")
    if estimated_seconds is not None and (type(estimated_seconds) is not int
            or not 1 <= estimated_seconds <= MAX_SECONDS):
        raise ValueError("Invalid commit estimate")
    observation = observe_budget(budget, observed_at, reserve_seconds=reserve_seconds)
    remaining = observation["remainingSeconds"]
    available = min(per_commit_seconds, max(0, remaining-reserve_seconds)) if remaining is not None else 0
    ready = observation["state"] == "RUNNING" and available > 0 and (
        estimated_seconds is None or estimated_seconds <= available)
    return {**observation, "admit": ready,
            "timeoutSeconds": available if ready else 0,
            "reason": "READY" if ready else ("COMMIT_DOES_NOT_FIT" if observation["state"] == "RUNNING"
                       else observation["state"])}


def _validated_retry_instants(hold):
    if not isinstance(hold, dict) or set(hold) != {"observedAt", "notBefore", "evidenceId"}:
        raise ValueError("Invalid persisted Retry-After observation")
    start, end = (_instant(hold[k]) for k in ("observedAt", "notBefore"))
    return _validate_retry_interval(start, end, hold["evidenceId"])


def _validate_retry_interval(start, end, evidence):
    if (end < start or not isinstance(evidence, str) or not evidence.strip()
            or len(evidence) > 256 or any(ord(c) < 32 or ord(c) == 127 for c in evidence)):
        raise ValueError("Invalid Retry-After interval or evidence identity")
    return start, end


def validate_retry_after(hold):
    """Validate a retained GitHub provider hold, not a local sleep timer."""
    _validated_retry_instants(hold)
    return True


def observe_retry_after(hold, observed_at):
    """Return a gate action or None once the actual observed hold elapsed."""
    start, end = _validated_retry_instants(hold)
    if observed_at is None:
        return "OBSERVE_CLOCK"
    now = _instant(observed_at)
    if now < start:
        return "CLOCK_REGRESSED"
    if now < end:
        return "WAIT_RETRY_AFTER"
    return None


def validate_retry_history(previous, current):
    """Retain the watermark even after expiry; new observations cannot shorten it."""
    if previous is None:
        if current is not None:
            validate_retry_after(current)
        return
    previous_start, previous_end = _validated_retry_instants(previous)
    if current is None:
        raise ValueError("Existing Retry-After watermark cannot disappear")
    current_start, current_end = _validated_retry_instants(current)
    if current_start < previous_start or current_end < previous_end:
        raise ValueError("Retry-After watermark cannot regress or shorten")
    if (current["evidenceId"] == previous["evidenceId"]
            and (current_start, current_end) != (previous_start, previous_end)):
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
    _validate_retry_interval(start, end, evidence_id)
    return {"observedAt": start.isoformat(), "notBefore": end.isoformat(),
            "evidenceId": evidence_id}
