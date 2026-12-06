"""Compact, evidence-bound view of a private checkpoint, not a replacement for it."""
from collections import Counter
from copy import deepcopy
import hashlib
import json

from autopilot.checkpoint import validate_checkpoint, plan_resume, requires_verification
from autopilot.bootstrap import immutable_read_key, validate_branch_name
from autopilot.time_budget import validate_budget, observe_budget


def _digest(checkpoint):
    return hashlib.sha256(json.dumps(checkpoint, ensure_ascii=True, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("ascii")).hexdigest()


def compact_checkpoint(checkpoint, *, scope_id, authorized, observed_head=None,
                       confirmed_operations=(), observed_at=None):
    """Preserve actionable records exactly, refer to all other records by digest.

    Keep the canonical private checkpoint intact. This is a private view, never
    public telemetry, an authorization grant, or independently verified evidence.
    Fresh HEAD and confirmed operation keys must come from the caller.
    """
    if type(authorized) is not bool:
        raise ValueError("Explicit current authorization required")
    if not authorized:
        raise PermissionError("Checkpoint context not authorized")
    if (not isinstance(scope_id, str) or not scope_id.strip()
            or any(ord(c) < 32 or ord(c) == 127 for c in scope_id)):
        raise ValueError("Expected private scope identity")
    validate_checkpoint(checkpoint)
    for key in ("repository", "branch", "head", "sessionId", "timeBudget"):
        if key not in checkpoint:
            raise ValueError("Full resumable checkpoint required: " + key)
    immutable_read_key(checkpoint["repository"], checkpoint["head"], "AGENTS.md")
    validate_branch_name(checkpoint["branch"])
    validate_budget(checkpoint["timeBudget"])
    decision = plan_resume(checkpoint, observed_head=observed_head,
                           confirmed_operations=confirmed_operations,
                           observed_at=observed_at)
    profiled = "profilePass" in checkpoint
    clock = (observe_budget(checkpoint["timeBudget"], observed_at)
             if profiled or observed_at is not None else None)
    if clock is not None and clock["state"] != "RUNNING":
        decision = {"action": clock["state"], "taskId": None}
    elif profiled and decision["action"] in {"EXECUTE", "VERIFY_EXISTING", "BLOCKED", "COMPLETE"}:
        # The generic resume planner does not know the ordered roadmap,
        # frozen membership or pass-specific caps. Require the full selector.
        decision = {"action": "RESELECT_PROFILE", "taskId": None}
    selected = [task for task in checkpoint["tasks"]
                if task["id"] == decision["taskId"] or task["state"] == "ACTIVE"
                or requires_verification(task)]
    counts = Counter(task["state"] for task in checkpoint["tasks"])
    # The retained records include criteria, evidence, operationKey and attempts
    # without editing their contents. All omitted records remain in the source.
    view = {"schema": "PRIVATE-CONTEXT-V1", "scopeId": scope_id,
            "checkpointDigest": _digest(checkpoint),
            "checkpointRevision": checkpoint.get("checkpointRevision", 0),
            "repository": checkpoint["repository"], "branch": checkpoint["branch"],
            "head": checkpoint["head"], "sessionId": checkpoint["sessionId"],
            "timeBudget": deepcopy(checkpoint["timeBudget"]),
            "decision": decision, "counts": dict(counts),
            "retained": deepcopy(selected),
            "omittedCount": len(checkpoint["tasks"]) - len(selected),
            "fullCheckpointRequiredForWrite": True}
    for key in ("profilePass", "retryAfter"):
        if key in checkpoint:
            view[key] = deepcopy(checkpoint[key])
    if clock is not None:
        view["clockObservation"] = clock
    return view


def verify_compact_context(view, checkpoint, *, scope_id, authorized,
                           observed_head=None, confirmed_operations=(), observed_at=None):
    """Rebuild from the complete current checkpoint before any continuation."""
    expected = compact_checkpoint(checkpoint, scope_id=scope_id,
        authorized=authorized, observed_head=observed_head,
        confirmed_operations=confirmed_operations, observed_at=observed_at)
    # Python equality alone conflates bool, int and float. Require exact
    # canonical JSON values as well as structural equality for private receipts.
    if view != expected or _digest(view) != _digest(expected):
        raise ValueError("Stale or changed compact context; reload full checkpoint")
    return deepcopy(expected["decision"])
