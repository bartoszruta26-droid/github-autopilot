"""Evidence-based run boundary policy; no control over host lifecycle."""
from autopilot.checkpoint import restored_target
from autopilot.next_task import choose_next
from autopilot.time_budget import observe_budget


def decide_run(checkpoint, *, observed_head, verified_ids=(), target=None,
               hard_limit=None, scope_exhausted=False, blocker_evidence=None,
               stop_reason=None, stop_evidence=None, confirmed_operations=(),
               observed_at=None, reserve_seconds=0):
    """Decide whether work should continue, without writing or creating tasks.

    verified_ids are distinct tasks verified in this run; callers must check
    actual acceptance evidence and authorized remaining goals independently.
    A target is never a hard cap. No assertion here can establish a host limit.
    """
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
    decision = choose_next(checkpoint, observed_head=observed_head,
                           confirmed_operations=confirmed_operations)
    action, task = decision["action"], decision["taskId"]
    if action in {"OBSERVE_HEAD", "RECONCILE_HEAD", "RECONCILE_ACTIVE",
                  "VERIFY_REMOTE", "VERIFY_EXISTING"}:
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
