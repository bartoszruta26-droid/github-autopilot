"""Observed timestamps and cooperative time-only status markers.

No timer, sleep, background task or delivery mechanism. The caller supplies
fresh real clock observations and persists the last emitted marker.
"""
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from autopilot.time_budget import (
    DEFAULT_COMMIT_SECONDS, _budget_observation_from_instants, _instant,
    _validated_budget_instants,
)

DEFAULT_INTERVAL_MINUTES = 1
DEFAULT_WAIT_INTERVAL_SECONDS = 10
DEFAULT_ZONE = "Europe/Warsaw"
MAX_TELEMETRY_DETAIL = 4096


def autopilot_marker(*, ascii_only=False):
    """Common identity of every AutoPilot message; explicit ASCII fallback."""
    if type(ascii_only) is not bool:
        raise ValueError("Expected explicit ASCII preference")
    return "[AP]" if ascii_only else "🤖"


def timestamp(observed_at, *, zone=DEFAULT_ZONE):
    """Normalize observed instants; an unavailable clock is explicit."""
    if observed_at is None:
        return {"observedAt": None, "localTime": None}
    return _timestamp_from_instant(_instant(observed_at), zone=zone)


def _timestamp_from_instant(instant, *, zone=DEFAULT_ZONE):
    """Format an already validated UTC instant without parsing it again."""
    try:
        tz = ZoneInfo(zone)
    except (ZoneInfoNotFoundError, OSError, ValueError):
        if zone != DEFAULT_ZONE:
            raise
        # Local timezone data is optional; the real UTC observation is not.
        local = None
    else:
        try:
            local = instant.astimezone(tz)
        except OverflowError:
            local = None
    return {"observedAt": instant.isoformat(),
            "localTime": local.isoformat() if local is not None else None}


def display_timestamp(stamp):
    """Use observed local time, then observed UTC; never invent an instant."""
    return stamp["localTime"] or stamp["observedAt"] or "TIME_UNKNOWN"


def _time_message(stamp, *, ascii_only):
    """Match the clock-first prefix used by operation and wait reports."""
    identity = autopilot_marker(ascii_only=ascii_only)
    prefix = identity if ascii_only else identity + " [AP]"
    return f"{prefix} [{display_timestamp(stamp)}] [TIME]"


def time_marker(budget, observed_at, *, last_marker_at=None,
                interval_minutes=DEFAULT_INTERVAL_MINUTES, zone=DEFAULT_ZONE,
                ascii_only=False):
    """Return at most one marker at a real observation, without replaying missed ticks."""
    if type(ascii_only) is not bool:
        raise ValueError("Expected explicit ASCII preference")
    if type(interval_minutes) is not int or not 1 <= interval_minutes <= 5:
        raise ValueError("Expected marker interval of 1–5 whole minutes")
    invalid_clock = False
    current = None
    if observed_at is not None:
        try:
            current = _instant(observed_at)
        except ValueError:
            # Treat only the fresh observation as unavailable; saved state
            # and marker order must still pass their strict validation.
            invalid_clock = True
    instants = _validated_budget_instants(budget)
    observation = _budget_observation_from_instants(budget, instants, current)
    state = observation["state"]
    start, _, previous = instants
    last = start if last_marker_at is None else _instant(last_marker_at)
    if not start <= last <= previous:
        raise ValueError("Marker outside saved observation interval")
    result = {"state": state, "budget": observation["budget"],
              "lastMarkerAt": None if last_marker_at is None else last.isoformat(),
              "marker": None}
    if invalid_clock:
        result["freshClock"] = "INVALID"
    if state not in ("RUNNING", "DRAIN"):
        return result
    if (current-last).total_seconds() < interval_minutes*60:
        return result
    stamp = _timestamp_from_instant(current, zone=zone)
    result["lastMarkerAt"] = stamp["observedAt"]
    result["marker"] = {**stamp, "text": _time_message(stamp, ascii_only=ascii_only),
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
    try:
        now = _instant(observed_at)
    except ValueError:
        # A bad fresh sample is not a warrant to erase saved time evidence.
        return {**result, "state": "TIME_UNKNOWN", "freshClock": "INVALID"}
    if now < previous:
        return {**result,"state":"CLOCK_REGRESSED"}
    gap = (now-last).total_seconds()
    result.update(gapSeconds=gap,lastObservedAt=now.isoformat())
    if gap < interval_seconds:
        return result
    stamp = _timestamp_from_instant(now)
    return {**result,"state":"DUE","marker":{**stamp,
            "text":_time_message(stamp, ascii_only=ascii_only),
            "delivery":"UNCONFIRMED"}}



def wait_diagnostic(*, started_at, last_progress_at, last_observed_at, observed_at,
                    planned_wait=False, write_pending=False,
                    idle_limit_seconds=DEFAULT_COMMIT_SECONDS):
    """Classify a real observation without claiming a timeout or transport failure.

    The caller owns authorization, real observation, persistence and recovery.
    An intentional provider wait is never treated as a stalled operation.
    """
    if any(type(flag) is not bool for flag in (planned_wait, write_pending)):
        raise ValueError("Explicit wait and pending-write observations required")
    if type(idle_limit_seconds) is not int or not 1 <= idle_limit_seconds <= DEFAULT_COMMIT_SECONDS:
        raise ValueError("Invalid idle diagnostic limit")
    start = _instant(started_at)
    progress = _instant(last_progress_at)
    previous = _instant(last_observed_at)
    if not start <= progress <= previous:
        raise ValueError("Invalid wait observation order")
    result = {"phase": "TIME_UNKNOWN", "idleSeconds": None, "elapsedSeconds": None,
              "idleLimitReached": None,
              "transportState": "UNKNOWN", "nextAction": "OBSERVE_CLOCK",
              "lastObservedAt": previous.isoformat(), "failureProven": False}
    if observed_at is None:
        return result
    try:
        current = _instant(observed_at)
    except ValueError:
        # Keep the already validated checkpoint; a fresh clock sample
        # cannot establish a stall or authorize another operation.
        return {**result, "freshClock": "INVALID"}
    if current < previous:
        return {**result, "phase": "CLOCK_REGRESSED"}
    idle = int((current - progress).total_seconds())
    result.update(idleSeconds=idle, elapsedSeconds=int((current - start).total_seconds()),
                  idleLimitReached=idle >= idle_limit_seconds and not planned_wait,
                  lastObservedAt=current.isoformat())
    if planned_wait:
        phase, action = "PLANNED_WAIT", "RESPECT_WAIT"
    elif idle >= 120:
        phase, action = "CHECKPOINT", "PRESERVE_AND_REVIEW"
    elif idle >= 60:
        phase, action = "RECOVERY", "REVIEW_FALLBACK"
    elif idle >= 30:
        phase, action = "STALL", "DIAGNOSE_TRANSPORT"
    elif idle >= 20:
        phase, action = "WATCH", "INSPECT_STATE"
    elif idle >= 10:
        phase, action = "SLOW", "OBSERVE_STATE"
    else:
        phase, action = "ACTIVE", "OBSERVE_STATE"
    if write_pending and not planned_wait and idle >= 30:
        action = "RECONCILE_WRITE"
    return {**result, "phase": phase, "nextAction": action}


def wait_heartbeat(*, wait_started_at, integration, observed_at, last_emitted_at,
                   last_observed_at, interval_seconds=DEFAULT_WAIT_INTERVAL_SECONDS, ascii_only=False,
                   last_progress_at=None, planned_wait=False, write_pending=False,
                   idle_limit_seconds=DEFAULT_COMMIT_SECONDS):
    """Cooperative wait-only heartbeat, not a timer or transport probe."""
    if (not isinstance(integration, str) or not integration or len(integration) > 64
            or not integration.isascii() or not all(c.isalnum() or c in " _.-" for c in integration)):
        raise ValueError("Invalid safe integration label")
    result = heartbeat_due(started_at=wait_started_at, last_emitted_at=last_emitted_at,
                           last_observed_at=last_observed_at, observed_at=observed_at,
                           interval_seconds=interval_seconds, ascii_only=ascii_only)
    diagnostic = wait_diagnostic(started_at=wait_started_at,
                                 last_progress_at=wait_started_at if last_progress_at is None else last_progress_at,
                                 last_observed_at=last_observed_at, observed_at=observed_at,
                                 planned_wait=planned_wait, write_pending=write_pending,
                                 idle_limit_seconds=idle_limit_seconds)
    result["diagnostic"] = diagnostic
    if result["marker"] is not None:
        elapsed = diagnostic["elapsedSeconds"]
        marker = result["marker"]
        # Use the canonical renderer without introducing a module import cycle.
        from autopilot.verbose import two_line_message
        detail = ("[WAIT] " + integration + " elapsed=" + str(elapsed)
                  + "s transport=UNKNOWN phase=" + diagnostic["phase"]
                  + " idle=" + str(diagnostic["idleSeconds"]) + "s"
                  + " idleLimitReached=" + str(diagnostic["idleLimitReached"]).lower()
                  + " nextAction=" + diagnostic["nextAction"])
        if planned_wait:
            detail += "; Jestem w stanie pauzy (planowane oczekiwanie)"
        marker.update(status="WAITING", integration=integration, waitingSeconds=elapsed,
                      transportState="UNKNOWN", diagnosticPhase=diagnostic["phase"],
                      plannedWait=planned_wait, idleSeconds=diagnostic["idleSeconds"],
                      idleLimitReached=diagnostic["idleLimitReached"], failureProven=False,
                      nextAction=diagnostic["nextAction"],
                      text=two_line_message("WAIT", detail, observed_at=observed_at,
                                            ascii_only=ascii_only))
    return result


class ObservedReporter:
    """Annotate actual gaps between report observations, without a timer.

    The timestamps are event observations, not proof of delivery, model
    reasoning, semantic progress or a stalled transport. Missing, invalid or
    older observations do not erase the last trustworthy watermark.
    """
    def __init__(self, report, *, gap_seconds=30):
        if not callable(report) or type(gap_seconds) is not int or gap_seconds < 1:
            raise ValueError("Invalid observed reporting policy")
        self._report = report
        self._gap_seconds = gap_seconds
        self._previous = None

    def __call__(self, status, detail, observed_at):
        annotation = ""
        if observed_at is not None:
            try:
                current = _instant(observed_at)
            except ValueError:
                # A malformed report-only observation is not a trusted time.
                annotation = "; reportObservationClock=INVALID"
                observed_at = None
            else:
                if self._previous is not None and current < self._previous:
                    annotation = "; reportObservationClock=REGRESSED_OR_OLDER"
                else:
                    if self._previous is not None:
                        gap = int((current-self._previous).total_seconds())
                        if gap >= self._gap_seconds:
                            annotation = ("; reportObservationGap=" + str(gap)
                                       + "s; cause=UNKNOWN; stallUnconfirmed")
                    self._previous = current
        # Optional clock context must not invalidate an otherwise valid report.
        if (annotation and isinstance(detail, str)
                and len(detail) + len(annotation) <= MAX_TELEMETRY_DETAIL):
            detail += annotation
        return self._report(status, detail, observed_at)


def observed_reporter(report):
    """Preserve one observation watermark across nested local batches."""
    if report is None or isinstance(report, ObservedReporter):
        return report
    return ObservedReporter(report)
