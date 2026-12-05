"""Observed timestamps and cooperative time-only status markers.

No timer, sleep, background task or delivery mechanism. The caller supplies
fresh real clock observations and persists the last emitted marker.
"""
from datetime import datetime, timezone
import re
from zoneinfo import ZoneInfo
from autopilot.time_budget import _instant, observe_budget

DEFAULT_INTERVAL_MINUTES = 1
DEFAULT_ZONE = "Europe/Warsaw"
# Historical zone offsets can contain seconds; accept them only for display.
_LOCAL_WITH_OFFSET_SECONDS = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?[+-](?:[01][0-9]|2[0-3]):[0-5][0-9]:"
    r"(?:0[1-9]|[1-5][0-9])"
)


def _valid_local_with_offset_seconds(value):
    if not isinstance(value, str) or not _LOCAL_WITH_OFFSET_SECONDS.fullmatch(value):
        return False
    try:
        datetime.fromisoformat(value).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return False
    return True


def autopilot_marker(*, ascii_only=False):
    """Common identity of every AutoPilot message; explicit ASCII fallback."""
    if type(ascii_only) is not bool:
        raise ValueError("Expected explicit ASCII preference")
    return "[AP]" if ascii_only else "🤖"


def message_prefix(local_time, *, ascii_only=False):
    """Render the common clock field without substituting an invented time."""
    identity = autopilot_marker(ascii_only=ascii_only)
    prefix = identity if ascii_only else identity + " [AP]"
    try:
        _instant(local_time)
    except ValueError:
        if not _valid_local_with_offset_seconds(local_time):
            local_time = "TIME_UNKNOWN"
    return f"{prefix} [{local_time}]"


def timestamp(observed_at, *, zone=DEFAULT_ZONE):
    """Normalize observed instants; an unavailable clock is explicit."""
    if observed_at is None:
        return {"observedAt": None, "localTime": None}
    instant = _instant(observed_at)
    try:
        local = instant.astimezone(ZoneInfo(zone))
    except OverflowError as exc:
        raise ValueError("Local clock observation outside the supported range") from exc
    return {"observedAt": instant.isoformat(), "localTime": local.isoformat()}


def time_marker(budget, observed_at, *, last_marker_at=None,
                interval_minutes=DEFAULT_INTERVAL_MINUTES, zone=DEFAULT_ZONE,
                ascii_only=False, reserve_seconds=0, pending_marker_at=None):
    """Render at most one marker and share the caller's commit drain window.

    The optional reserve changes readiness, never the deadline or observation.
    Pass only a clock value whose delivery the caller has confirmed as
    last_marker_at. A returned lastMarkerAt is a candidate, not confirmation.
    While delivery is uncertain, pass that candidate as pending_marker_at.
    """
    if type(ascii_only) is not bool:
        raise ValueError("Expected explicit ASCII preference")
    if type(interval_minutes) is not int or not 1 <= interval_minutes <= 5:
        raise ValueError("Expected marker interval of 1–5 whole minutes")
    observation = observe_budget(budget, observed_at, reserve_seconds=reserve_seconds)
    state = observation["state"]
    start = _instant(budget["startedAt"])
    last = start if last_marker_at is None else _instant(last_marker_at)
    previous = _instant(budget["lastObservedAt"])
    if not start <= last <= previous:
        raise ValueError("Marker outside saved observation interval")
    pending = _instant(pending_marker_at) if pending_marker_at is not None else None
    if pending is not None and not last < pending <= previous:
        raise ValueError("Invalid pending timed marker observation")
    result = {"state": state, "budget": observation["budget"],
              "lastMarkerAt": None if last_marker_at is None else last.isoformat(),
              "lastConfirmedMarkerAt": None if last_marker_at is None else last.isoformat(),
              "marker": None}
    if state not in ("RUNNING", "DRAIN"):
        return result
    if pending is not None:
        return {**result, "state": "DELIVERY_UNCONFIRMED"}
    current = _instant(observed_at)
    if (current-last).total_seconds() < interval_minutes*60:
        return result
    stamp = timestamp(observed_at, zone=zone)
    result["lastMarkerAt"] = stamp["observedAt"]
    prefix = message_prefix(stamp["localTime"], ascii_only=ascii_only)
    result["marker"] = {**stamp, "text": prefix + " [TIME]",
                        "elapsedSeconds": observation["elapsedSeconds"],
                        "remainingSeconds": observation["remainingSeconds"],
                        "delivery": "UNCONFIRMED"}
    return result

def heartbeat_due(*, started_at, last_emitted_at, last_observed_at, observed_at,
                  interval_seconds=60, enabled=True, ascii_only=False, deadline_at=None,
                  pending_emission_at=None):
    """Decide at a real observation; optional deadline suppresses timed heartbeats.

    Callers pass the unchanged run deadline, and record actual delivery separately.
    When delivery of a prior send is unknown, pass the saved observation that
    accompanied it as pending_emission_at. A new marker is suppressed until
    the caller reconciles delivery and clears that value.
    """
    if type(enabled) is not bool or type(ascii_only) is not bool:
        raise ValueError("Explicit reporting preferences required")
    if type(interval_seconds) is not int or interval_seconds < 1:
        raise ValueError("Expected positive interval")
    start = _instant(started_at)
    deadline = _instant(deadline_at) if deadline_at is not None else None
    if deadline is not None and deadline <= start:
        raise ValueError("Heartbeat deadline must be later than start")
    last = _instant(last_emitted_at) if last_emitted_at is not None else start
    previous = _instant(last_observed_at)
    if not start <= last <= previous:
        raise ValueError("Invalid heartbeat observation order")
    pending = _instant(pending_emission_at) if pending_emission_at is not None else None
    if pending is not None and not last < pending <= previous:
        raise ValueError("Invalid pending heartbeat observation")
    result = {"state":"NOT_DUE","marker":None,"gapSeconds":None,
              "lastObservedAt":previous.isoformat()}
    if not enabled:
        return {**result,"state":"DISABLED"}
    if observed_at is None:
        return {**result,"state":"TIME_UNKNOWN"}
    now = _instant(observed_at)
    if now < previous:
        return {**result,"state":"CLOCK_REGRESSED"}
    gap = (now-last).total_seconds()
    result.update(gapSeconds=gap,lastObservedAt=now.isoformat())
    if deadline is not None and now >= deadline:
        return {**result,"state":"TIME_END"}
    if pending is not None:
        return {**result,"state":"DELIVERY_UNCONFIRMED"}
    if gap < interval_seconds:
        return result
    stamp = timestamp(observed_at)
    prefix = message_prefix(stamp["localTime"], ascii_only=ascii_only)
    return {**result,"state":"DUE","marker":{**stamp,
            "text":prefix+" [TIME]",
            "delivery":"UNCONFIRMED"}}
