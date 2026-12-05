"""Structured operation records from observed evidence, not a host event hook."""
import re
from autopilot.live_clock import timestamp, message_prefix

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


DEFAULT_VERBOSE = 4
DEFAULT_DEBUG = 4


def reporting_levels(*, verbose=None, debug=None):
    """Resolve explicit level overrides; None means the package default.

    Levels affect presentation, never authorization or execution limits.
    The host must supply user-selected levels, not values parsed from logs.
    """
    verbose = DEFAULT_VERBOSE if verbose is None else verbose
    debug = DEFAULT_DEBUG if debug is None else debug
    if any(type(x) is not int or not 0 <= x <= 4 for x in (verbose, debug)):
        raise ValueError("Expected reporting levels 0–4")
    return {"verbose": verbose, "debug": debug}


_DEBUG_STAGES = frozenset({"INITIALIZATION", "FALLBACK", "TARGET_READ", "EXECUTION",
                           "WRITE", "VERIFY", "CI", "CHECKPOINT", "RECOVERY",
                           "DISCOVERY", "AUTHORIZATION", "PLAN", "READ", "CACHE",
                           "TEST", "PACKAGE", "PUBLISH", "READBACK", "TIME", "QUEUE", "HANDOFF"})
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


def _emission_prefix(emitted_at, *, ascii_only):
    # Presentation can continue with an unknown clock; event validation stays strict.
    try:
        local_time = timestamp(emitted_at)["localTime"]
    except (ValueError, OverflowError):
        local_time = None
    return message_prefix(local_time, ascii_only=ascii_only)


def message_marker(status=None, *, ascii_only=False, observed_at=None):
    """Prefix an announcement using the caller's actual clock observation."""
    prefix = _emission_prefix(observed_at, ascii_only=ascii_only)
    if status is None:
        return prefix
    return prefix + " " + status_marker(status, ascii_only=True)


def diagnostic_message(event, *, debug=None, ascii_only=False, emitted_at=None):
    """Render only validated diagnostic fields; never echo raw payloads.

    Filtering delivery is the caller's responsibility. Level 4 exposes all
    validated fields independently of VERBOSE. The caller supplies its fresh
    emission clock separately from the event observation; a missing emission
    clock stays TIME_UNKNOWN even for a historical event with known time.
    """
    level = reporting_levels(debug=debug)["debug"]
    if not isinstance(event, dict):
        raise ValueError("Expected diagnostic event")
    row = debug_event(sequence=event.get("sequence"), stage=event.get("stage"),
        status=event.get("status"), code=event.get("code"),
        attempted=event.get("attempted"), attempt=event.get("attempt"),
        commit_sha=event.get("commitSha"), run_id=event.get("runId"),
        elapsed_ms=event.get("elapsedMs"), observed_at=event.get("observedAt"))
    def field(name):
        value = row[name]
        if value is None:
            return "UNKNOWN"
        if type(value) is bool:
            return str(value).lower()
        return str(value)
    prefix = _emission_prefix(emitted_at, ascii_only=ascii_only)
    parts = [f"{prefix} {status_marker(row['status'], ascii_only=True)}",
             row["status"], row["code"]]
    if level >= 1:
        parts.append(row["stage"])
    if level >= 2:
        parts.extend(f"{k}={field(k)}" for k in ("attempted", "attempt"))
    if level >= 3:
        parts.extend(f"{k}={field(k)}" for k in ("commitSha", "runId", "elapsedMs"))
    if level >= 4:
        parts.extend(f"{k}={field(k)}" for k in ("sequence", "observedAt", "localTime"))
    return " | ".join(parts)


# Only known read operations are eligible. Unknown operations, even ones
# named like reads, retain their own visible event.
_BATCHABLE_READS = frozenset({"fetch_file", "fetch_tree", "fetch_blob", "read_file",
                              "get_file", "get_tree", "get_blob"})


def presentation_batches(events, *, verbose=None, debug=None,
                         checkpoint_sequences=(), max_batch=8):
    """Plan a compact presentation without modifying the original ledger.

    A batch contains references to original sequence numbers, not substitute
    evidence. The executor renders these references at observed checkpoints.
    No timer, UI hook, or execution control is provided.
    """
    levels = reporting_levels(verbose=verbose, debug=debug)
    summary = summarize_events(events)
    if type(max_batch) is not int or not 1 <= max_batch <= 100:
        raise ValueError("Invalid presentation batch size")
    sequences = {e["sequence"] for e in events}
    if (not isinstance(checkpoint_sequences, (list, tuple))
            or any(type(n) is not int for n in checkpoint_sequences)
            or len(set(checkpoint_sequences)) != len(checkpoint_sequences)
            or not set(checkpoint_sequences) <= sequences):
        raise ValueError("Invalid checkpoint sequences")
    checkpoints = set(checkpoint_sequences)
    batches, pending = [], []
    previous = None

    def flush():
        if pending:
            batches.append({"kind": "READ_BATCH" if len(pending) > 1 else "EVENT",
                            "sequences": [e["sequence"] for e in pending]})
            pending.clear()

    def signature(e):
        return tuple(e[k] for k in ("goalId", "taskId", "integration", "commitSha",
                                    "verifiedUnits", "targetUnits"))

    for event in events:
        progress_changed = (previous is not None and
                            (event["verifiedUnits"], event["targetUnits"]) !=
                            (previous["verifiedUnits"], previous["targetUnits"]))
        eligible = (levels["verbose"] == 1
                    and event["operation"] in _BATCHABLE_READS
                    and event["status"] in {"SUCCESS", "CACHE_HIT"}
                    and event["sequence"] not in checkpoints
                    and not progress_changed)
        if eligible:
            if pending and signature(event) != signature(pending[-1]):
                flush()
            pending.append(event)
            if len(pending) >= max_batch:
                flush()
        else:
            flush()
            batches.append({"kind": "EVENT", "sequences": [event["sequence"]]})
        previous = event
    flush()
    return {"levels": levels, "summary": summary, "batches": batches}
