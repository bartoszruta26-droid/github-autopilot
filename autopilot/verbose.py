"""Structured operation records from observed evidence, not a host event hook."""
import re
from autopilot.live_clock import timestamp

STATUSES = frozenset({"STARTED", "SUCCESS", "FAILURE", "WAITING", "SKIPPED",
                      "BLOCKED", "RETRY", "CACHE_HIT", "UNKNOWN"})


def operation_event(*, sequence, goal_id, task_id, integration, operation, status,
                    verified_units, target_units, evidence, commit_sha=None,
                    next_operation, observed_at=None):
    for value, minimum in ((sequence, 1), (verified_units, 0), (target_units, 1)):
        if type(value) is not int or value < minimum:
            raise ValueError("Invalid event counter")
    for value in (goal_id, task_id, integration, operation, next_operation):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Expected event label")
    if not isinstance(status, str) or status not in STATUSES:
        raise ValueError("Invalid operation status")
    if not isinstance(evidence, (list, tuple)) or any(
            not isinstance(item, str) or not item.strip() for item in evidence):
        raise ValueError("Invalid event evidence")
    if status != "STARTED" and not evidence:
        raise ValueError("Observed result requires evidence or reason")
    if commit_sha is not None and (not isinstance(commit_sha, str)
                                  or not re.fullmatch(r"[a-f0-9]{40}", commit_sha)):
        raise ValueError("Expected full SHA")
    return {**timestamp(observed_at), "sequence": sequence, "goalId": goal_id, "taskId": task_id,
            "integration": integration, "operation": operation, "status": status,
            "verifiedUnits": verified_units, "targetUnits": target_units,
            "progress": f"{verified_units}/{target_units}", "evidence": list(evidence),
            "commitSha": commit_sha, "nextOperation": next_operation}


def summarize_events(events):
    if not isinstance(events, (list, tuple)):
        raise ValueError("Expected ordered events")
    previous_sequence, previous_count = 0, 0
    target = None
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("Expected operation event")
        checked = operation_event(sequence=event.get("sequence"), goal_id=event.get("goalId"),
            task_id=event.get("taskId"), integration=event.get("integration"),
            operation=event.get("operation"), status=event.get("status"),
            verified_units=event.get("verifiedUnits"), target_units=event.get("targetUnits"),
            evidence=event.get("evidence"), commit_sha=event.get("commitSha"),
            next_operation=event.get("nextOperation"), observed_at=event.get("observedAt"))
        if checked["sequence"] <= previous_sequence or checked["verifiedUnits"] < previous_count:
            raise ValueError("Events out of order or progress decreased")
        previous_sequence, previous_count = checked["sequence"], checked["verifiedUnits"]
        target = checked["targetUnits"]
    return {"operations": len(events), "verifiedUnits": previous_count, "targetUnits": target}


DEFAULT_VERBOSE = 3
DEFAULT_DEBUG = 3


def reporting_levels(*, verbose=None, debug=None):
    """Resolve explicit level overrides; None means the package default.

    Levels affect presentation, never authorization or execution limits.
    The host must supply user-selected levels, not values parsed from logs.
    """
    verbose = DEFAULT_VERBOSE if verbose is None else verbose
    debug = DEFAULT_DEBUG if debug is None else debug
    if any(type(x) is not int or not 0 <= x <= 3 for x in (verbose, debug)):
        raise ValueError("Expected reporting levels 0–3")
    return {"verbose": verbose, "debug": debug}


_DEBUG_STAGES = frozenset({"INITIALIZATION", "FALLBACK", "TARGET_READ", "EXECUTION",
                           "WRITE", "VERIFY", "CI", "CHECKPOINT", "RECOVERY"})
_DEBUG_CODES = frozenset({"OBSERVED", "SKILL_UNAVAILABLE", "NO_TOOL", "NO_ACCESS",
    "INITIALIZATION_NOT_ADVANCED", "NO_VERIFIED_WORK", "NOT_ATTEMPTED",
    "TRANSPORT_ERROR", "TIMEOUT", "CONFLICT", "CONFIRMATION_REQUIRED",
    "INVALID_RESULT", "CI_FAILED", "RECONCILE_REQUIRED", "RECOVERED", "UNKNOWN"})


def debug_event(*, sequence, stage, status, code, attempted, attempt=None,
                commit_sha=None, run_id=None, elapsed_ms=None, observed_at=None):
    """A minimal safe diagnostic record with no free-form remote payload.

    Only allowlisted codes and observed numeric identifiers are accepted.
    The executor supplies actual observations; this helper does not observe
    the host, perform retries, or infer the cause of an unknown failure.
    """
    if type(sequence) is not int or sequence < 1:
        raise ValueError("Invalid diagnostic sequence")
    if not isinstance(stage, str) or stage not in _DEBUG_STAGES:
        raise ValueError("Invalid diagnostic stage")
    if not isinstance(status, str) or status not in STATUSES:
        raise ValueError("Invalid diagnostic status")
    if not isinstance(code, str) or code not in _DEBUG_CODES:
        raise ValueError("Invalid diagnostic code")
    if type(attempted) is not bool:
        raise ValueError("Expected actual attempt observation")
    if attempted:
        if type(attempt) is not int or attempt < 1:
            raise ValueError("Expected actual attempt number")
        if code == "NOT_ATTEMPTED":
            raise ValueError("Inconsistent attempt code")
    elif attempt is not None or status in {"SUCCESS", "FAILURE", "STARTED", "RETRY"}:
        raise ValueError("Unobserved attempt cannot claim execution")
    if commit_sha is not None and (not isinstance(commit_sha, str)
                                  or not re.fullmatch(r"[a-f0-9]{40}", commit_sha)):
        raise ValueError("Expected full SHA")
    for value, minimum in ((run_id, 1), (elapsed_ms, 0)):
        if value is not None and (type(value) is not int or value < minimum):
            raise ValueError("Invalid observed numeric diagnostic")
    if elapsed_ms is not None and not attempted:
        raise ValueError("Unobserved attempt cannot have measured time")
    return {**timestamp(observed_at), "sequence": sequence, "stage": stage, "status": status, "code": code,
            "attempted": attempted, "attempt": attempt, "commitSha": commit_sha,
            "runId": run_id, "elapsedMs": elapsed_ms}


_STATUS_MARKERS = {
    "STARTED": ("▶️", "[START]"),
    "SUCCESS": ("✅", "[OK]"),
    "FAILURE": ("❌", "[ERR]"),
    "WAITING": ("⏳", "[WAIT]"),
    "SKIPPED": ("⏭️", "[SKIP]"),
    "BLOCKED": ("⚠️", "[BLOCKED]"),
    "RETRY": ("🔄", "[RETRY]"),
    "CACHE_HIT": ("📚", "[CACHE]"),
    "UNKNOWN": ("❔", "[UNKNOWN]"),
}


def status_marker(status, *, ascii_only=False):
    """Render an observed status without changing evidence, level or authority."""
    if type(ascii_only) is not bool:
        raise ValueError("Expected explicit ASCII preference")
    if not isinstance(status, str) or status not in STATUSES:
        raise ValueError("Invalid operation status")
    return _STATUS_MARKERS[status][1 if ascii_only else 0]
