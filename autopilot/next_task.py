"""Priority-aware single-repository planner. Original implementation."""
from autopilot.checkpoint import validate_checkpoint, MAX_OPERATION_ATTEMPTS, requires_verification
from autopilot.bootstrap import immutable_read_key
from autopilot.time_budget import observe_retry_after


def choose_next(checkpoint, *, observed_head, confirmed_operations=(), blocked_tasks=(), observed_at=None):
    """Return one decision, never mutate checkpoint or infer remote evidence."""
    validate_checkpoint(checkpoint)
    repo, head = checkpoint.get("repository"), checkpoint.get("head")
    immutable_read_key(repo, head, "README.md")
    if not isinstance(confirmed_operations, (tuple, list, set, frozenset)) or any(
            not isinstance(k, str) or not k.strip() for k in confirmed_operations):
        raise ValueError("Invalid confirmed operations")
    confirmed = set(confirmed_operations)
    tasks = checkpoint["tasks"]
    if (not isinstance(blocked_tasks, (list, tuple, set, frozenset))
            or any(not isinstance(key, str) or not key.strip() for key in blocked_tasks)
            or len(set(blocked_tasks)) != len(blocked_tasks)
            or not set(blocked_tasks) <= {t["id"] for t in tasks}):
        raise ValueError("Invalid resource-blocked task IDs")
    blocked = set(blocked_tasks)
    scores = {}
    for task in tasks:
        priority, impact, effort = (task.get("priority", 50), task.get("impact", 50),
                                    task.get("effort", 1))
        if (type(priority) is not int or not 0 <= priority <= 100
                or type(impact) is not int or not 0 <= impact <= 100
                or type(effort) is not int or not 1 <= effort <= 100):
            raise ValueError("Invalid task ranking")
        scores[task["id"]] = (priority, impact, effort)

    def result(action, task=None):
        return {"action": action, "taskId": task["id"] if task else None}

    if "retryAfter" in checkpoint:
        hold = observe_retry_after(checkpoint["retryAfter"], observed_at)
        if hold is not None:
            return result(hold)
    if observed_head is None:
        return result("OBSERVE_HEAD")
    immutable_read_key(repo, observed_head, "README.md")
    if observed_head != head:
        return result("RECONCILE_HEAD")
    pending = min((t for t in tasks if t["state"] == "ACTIVE"),
                  key=lambda t: t["id"], default=None)
    if pending is not None:
        return result("RECONCILE_ACTIVE", pending)
    pending = min((t for t in tasks if requires_verification(t)),
                  key=lambda t: t["id"], default=None)
    if pending is not None:
        return result("VERIFY_REMOTE", pending)
    done = {t["id"] for t in tasks if t["state"] == "DONE"}
    # Reconcile a previously observed mutation before initiating a new one.
    known = min((t for t in tasks if t["state"] in {"READY", "BLOCKED"}
                 and t.get("operationKey") in confirmed
                 and set(t["dependsOn"]) <= done
                 and not t.get("externalDependsOn")),
                key=lambda t: t["id"], default=None)
    if known is not None:
        return result("VERIFY_EXISTING", known)
    ready = [t for t in tasks if t["state"] == "READY"
             and t["id"] not in blocked
             and t.get("attempts", 0) < MAX_OPERATION_ATTEMPTS
             and set(t["dependsOn"]) <= done and not t.get("externalDependsOn")]
    if not ready:
        return result("COMPLETE" if len(done) == len(tasks) else "BLOCKED")
    unlocks = {t["id"]: 0 for t in ready}
    for dependent in tasks:
        if (dependent["state"] != "READY" or dependent["id"] in blocked
                or dependent.get("externalDependsOn")
                or dependent.get("attempts", 0) >= MAX_OPERATION_ATTEMPTS):
            continue
        remaining = set(dependent["dependsOn"]) - done
        if len(remaining) == 1:
            key = next(iter(remaining))
            if key in unlocks:
                unlocks[key] += 1

    def rank(task):
        key = task["id"]
        priority, impact, effort = scores[key]
        return (-priority, -unlocks[key], -impact, effort, key)

    return result("EXECUTE", min(ready, key=rank))
