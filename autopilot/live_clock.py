"""Observed timestamps and cooperative time-only status markers.

No timer, sleep, background task or delivery mechanism. The caller supplies
fresh real clock observations and persists the last emitted marker.
"""
from zoneinfo import ZoneInfo
from autopilot.time_budget import _instant, observe_budget

DEFAULT_INTERVAL_MINUTES = 1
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
    if type(interval_minutes) is not int or not 1 <= interval_minutes <= 5:
        raise ValueError("Expected marker interval of 1–5 whole minutes")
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

def heartbeat_due(*, started_at, last_emitted_at, last_observed_at, observed_at,
                  interval_seconds=60, enabled=True, ascii_only=False):
    """Decide at a real observation; caller records actual delivery separately."""
    if type(enabled) is not bool or type(ascii_only) is not bool:
        raise ValueError("Explicit reporting preferences required")
    if type(interval_seconds) is not int or interval_seconds < 1:
        raise ValueError("Expected positive interval")
    start = _instant(started_at)
    last = _instant(last_emitted_at) if last_emitted_at is not None else start
    previous = _instant(last_observed_at)
    if not start <= last <= previous:
        raise ValueError("Invalid heartbeat observation order")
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
    if gap < interval_seconds:
        return result
    stamp = timestamp(observed_at)
    prefix = "[AP]" if ascii_only else "🤖 [AP]"
    return {**result,"state":"DUE","marker":{**stamp,
            "text":prefix+" [TIME] "+stamp["localTime"],
            "delivery":"UNCONFIRMED"}}


def wait_heartbeat(*, wait_started_at, integration, observed_at, last_emitted_at,
                   last_observed_at, interval_seconds=60, ascii_only=False):
    """Cooperative wait-only heartbeat, not a timer or transport probe."""
    if (not isinstance(integration, str) or not integration or len(integration) > 64
            or not integration.isascii() or not all(c.isalnum() or c in " _.-" for c in integration)):
        raise ValueError("Invalid safe integration label")
    result = heartbeat_due(started_at=wait_started_at, last_emitted_at=last_emitted_at,
                           last_observed_at=last_observed_at, observed_at=observed_at,
                           interval_seconds=interval_seconds, ascii_only=ascii_only)
    if result["marker"] is not None:
        elapsed = int((_instant(observed_at) - _instant(wait_started_at)).total_seconds())
        marker = result["marker"]
        prefix = "[AP]" if ascii_only else "🤖 [AP]"
        marker.update(status="WAITING", integration=integration, waitingSeconds=elapsed,
                      transportState="UNKNOWN", text=(prefix + " [" + marker["localTime"]
                      + "] [WAIT] " + integration + " elapsed=" + str(elapsed)
                      + "s [DEBUG] transport=UNKNOWN"))
    return result
