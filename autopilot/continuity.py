"""Evidence-based run boundary policy; no control over host lifecycle."""
from copy import deepcopy
from autopilot.bootstrap import immutable_read_key
from autopilot.checkpoint import (restored_target, validate_checkpoint, next_adaptive_target,
                                 validate_budget_history, validate_task_history, validate_profile_history)
from autopilot.next_task import _choose_next_validated
from autopilot.time_budget import observe_budget, validate_retry_history


def decide_run(checkpoint, *, observed_head, verified_ids=(), target=None,
               hard_limit=None, scope_exhausted=False, blocker_evidence=None,
               stop_reason=None, stop_evidence=None, confirmed_operations=(),
               observed_at=None, reserve_seconds=0, blocked_tasks=()):
    """Decide whether work should continue, without writing or creating tasks.

    verified_ids are distinct tasks verified in this run; callers must check
    actual acceptance evidence and authorized remaining goals independently.
    A target is never a hard cap. No assertion here can establish a host limit.
    """
    # Restoring the target validates the full checkpoint before any early return.
    saved_target = restored_target(checkpoint)
    target = saved_target if target is None else target
    if type(target) is not int or target < 1:
        raise ValueError("Invalid target")
    if hard_limit is not None and (type(hard_limit) is not int or hard_limit < 1):
        raise ValueError("Invalid hard limit")
    if type(scope_exhausted) is not bool:
        raise ValueError("Invalid scope exhaustion")
    if not isinstance(verified_ids, (list, tuple)) or any(
            not isinstance(k, str) or not k.strip() for k in verified_ids):
        raise ValueError("Invalid verified IDs")
    done = {t["id"] for t in checkpoint["tasks"] if t["state"] == "DONE"}
    if len(set(verified_ids)) != len(verified_ids) or not set(verified_ids) <= done:
        raise ValueError("Verified units must be distinct completed tasks")
    for evidence in (blocker_evidence, stop_evidence):
        if evidence is not None and (not isinstance(evidence, str) or not evidence.strip()):
            raise ValueError("Expected non-empty evidence")
    if stop_reason not in (None, "USER_STOP", "HOST_LIMIT"):
        raise ValueError("Invalid stop reason")
    if stop_reason is not None and stop_evidence is None:
        raise ValueError("Stop requires observed evidence")
    count = len(verified_ids)
    clock = None
    if "timeBudget" in checkpoint:
        clock = observe_budget(checkpoint["timeBudget"], observed_at,
                               reserve_seconds=reserve_seconds)
    def result(action, task=None, terminal=False):
        output = {"action": action, "taskId": task, "terminal": terminal,
                  "verifiedUnits": count, "targetUnits": target,
                  "targetReached": count >= target, "hardLimit": hard_limit}
        if clock is not None:
            output["time"] = clock
        return output
    if stop_reason:
        return result(stop_reason, terminal=True)
    if clock is not None:
        if clock["state"] == "TIME_END":
            return result("TIME_END", terminal=True)
        if clock["state"] in {"OBSERVE_CLOCK", "CLOCK_REGRESSED"}:
            return result(clock["state"])
    decision = _choose_next_validated(
        checkpoint, observed_head=observed_head, confirmed_operations=confirmed_operations,
        blocked_tasks=blocked_tasks, observed_at=observed_at)
    action, task = decision["action"], decision["taskId"]
    if action in {"OBSERVE_HEAD", "RECONCILE_HEAD", "RECONCILE_ACTIVE",
                  "VERIFY_REMOTE", "VERIFY_EXISTING", "WAIT_RETRY_AFTER", "OBSERVE_CLOCK", "CLOCK_REGRESSED"}:
        return result(action, task)
    if action == "COMPLETE" and scope_exhausted:
        return result("COMPLETE", terminal=True)
    if hard_limit is not None and count >= hard_limit:
        return result("BATCH_END", terminal=True)
    if clock is not None and clock["state"] == "DRAIN":
        return result("TIME_DRAIN", terminal=True)
    if action == "EXECUTE":
        return result(action, task)
    if not scope_exhausted:
        return result("PLAN_NEXT_GOAL")
    if blocker_evidence is not None:
        return result("BLOCKED", terminal=True)
    return result("REVIEW_BLOCKERS")



def record_run_outcome(baseline, checkpoint, *, verified_ids, observed_head,
                       target=None, regressions=0, interventions=0,
                       overloaded=False, external_failure=False):
    """Build an adaptation snapshot from two independently verified states.

    Baseline is the retained start-of-run snapshot, not an arbitrary earlier
    checkpoint. The caller must independently verify each newly DONE task.
    This pure helper does not persist the outcome or observe the host.
    """
    validate_checkpoint(baseline)
    validate_checkpoint(checkpoint)
    for field in ("version", "repository", "branch", "sessionId"):
        if baseline.get(field) != checkpoint.get(field):
            raise ValueError(f"Run identity changed: {field}")
    if not isinstance(checkpoint.get("branch"), str):
        raise ValueError("A scoped checkpoint is required")
    immutable_read_key(baseline.get("repository"), baseline.get("head"), "README.md")
    immutable_read_key(checkpoint.get("repository"), checkpoint.get("head"), "README.md")
    if observed_head != checkpoint["head"]:
        raise ValueError("Current HEAD is not confirmed")
    if checkpoint.get("checkpointRevision", 0) < baseline.get("checkpointRevision", 0):
        raise ValueError("Checkpoint revision regressed")
    before = {t["id"]: t for t in baseline["tasks"] if t["state"] == "DONE"}
    after = {t["id"]: t for t in checkpoint["tasks"] if t["state"] == "DONE"}
    validate_budget_history(baseline, checkpoint)
    validate_retry_history(baseline.get("retryAfter"), checkpoint.get("retryAfter"))
    validate_task_history(baseline["tasks"], checkpoint["tasks"])
    if "profilePass" in baseline:
        old_pass = baseline["profilePass"]["passNumber"]
        if "profilePass" not in checkpoint or checkpoint["profilePass"]["passNumber"] < old_pass:
            raise ValueError("Saved profile pass cannot disappear or regress")
        # A run can span multiple committed transitions. Only compare frozen
        # membership and cumulative counts while still in the same pass.
        if checkpoint["profilePass"]["passNumber"] == old_pass:
            validate_profile_history(baseline, checkpoint)
    if (not isinstance(verified_ids, (list, tuple))
            or any(not isinstance(key, str) or not key.strip() for key in verified_ids)
            or len(set(verified_ids)) != len(verified_ids)
            or set(verified_ids) != set(after) - set(before)):
        raise ValueError("Verified IDs must match distinct newly DONE tasks")
    target = restored_target(baseline) if target is None else target
    next_target, reason = next_adaptive_target(
        target, len(verified_ids), regressions, interventions, overloaded,
        external_failure)
    outcome = {"target": target, "verifiedUnits": len(verified_ids),
               "regressions": regressions, "interventions": interventions,
               "overloaded": overloaded, "externalFailure": external_failure,
               "nextTarget": next_target, "reason": reason}
    existing = checkpoint.get("adaptation")
    if existing != baseline.get("adaptation") and existing != outcome:
        raise ValueError("Run outcome already changed; reconcile the baseline")
    updated = deepcopy(checkpoint)
    updated["adaptation"] = outcome
    validate_checkpoint(updated)
    return updated
