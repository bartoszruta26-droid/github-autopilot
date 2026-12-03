"""Observed timestamps and cooperative time-only status markers.

No timer, sleep, background task or delivery mechanism. The caller supplies
fresh real clock observations and persists the last emitted marker.
"""
from zoneinfo import ZoneInfo
from autopilot.time_budget import _instant, observe_budget

DEFAULT_INTERVAL_MINUTES = 3
DEFAULT_ZONE = "Europe/Warsaw"


def autopilot_marker(*, ascii_only=False):
    """Common identity of every AutoPilot message; explicit ASCII fallback."""
    if type(ascii_only) is not bool:
        raise ValueError("Expected explicit ASCII preference")
    return "[AP]" if ascii_only else "🤖"


def timestamp(observed_at, *, zone=DEFAULT_ZONE):
    """Normalize observed instants; an unavailable clock is explicit."""
    if observed_at is None:
        return {"observedAt": None, "localTime": None}
    instant = _instant(observed_at)
    local = instant.astimezone(ZoneInfo(zone))
    return {"observedAt": instant.isoformat(), "localTime": local.isoformat()}


def time_marker(budget, observed_at, *, last_marker_at=None,
                interval_minutes=DEFAULT_INTERVAL_MINUTES, zone=DEFAULT_ZONE,
                ascii_only=False):
    """Return at most one marker at a real observation, without replaying missed ticks."""
    if type(ascii_only) is not bool:
        raise ValueError("Expected explicit ASCII preference")
    if type(interval_minutes) is not int or not 2 <= interval_minutes <= 5:
        raise ValueError("Expected marker interval of 2–5 whole minutes")
    observation = observe_budget(budget, observed_at)
    state = observation["state"]
    start = _instant(budget["startedAt"])
    last = start if last_marker_at is None else _instant(last_marker_at)
    if not start <= last <= _instant(budget["lastObservedAt"]):
        raise ValueError("Marker outside saved observation interval")
    result = {"state": state, "budget": observation["budget"],
              "lastMarkerAt": None if last_marker_at is None else last.isoformat(),
              "marker": None}
    if state not in ("RUNNING", "DRAIN"):
        return result
    current = _instant(observed_at)
    if (current-last).total_seconds() < interval_minutes*60:
        return result
    stamp = timestamp(observed_at, zone=zone)
    result["lastMarkerAt"] = stamp["observedAt"]
    prefix = autopilot_marker(ascii_only=ascii_only) + (" [TIME] " if ascii_only else " 🕒 ")
    result["marker"] = {**stamp, "text": prefix + stamp["localTime"],
                        "elapsedSeconds": observation["elapsedSeconds"],
                        "remainingSeconds": observation["remainingSeconds"]}
    return result
