"""Priority-aware single-repository planner. Original implementation."""
from autopilot.checkpoint import checkpoint_time_gate, validate_checkpoint, MAX_OPERATION_ATTEMPTS, requires_verification
from autopilot.bootstrap import immutable_read_key


def choose_next(checkpoint, *, observed_head, confirmed_operations=(), blocked_tasks=(), observed_at=None):
    """Return one decision, never mutate checkpoint or infer remote evidence."""
    validate_checkpoint(checkpoint)
    return _choose_next_validated(checkpoint, observed_head=observed_head,
                                  confirmed_operations=confirmed_operations,
                                  blocked_tasks=blocked_tasks, observed_at=observed_at)


def _choose_next_validated(checkpoint, *, observed_head, confirmed_operations, blocked_tasks, observed_at):
    """Plan from a checkpoint already validated by the caller."""
    repo, head = checkpoint.get("repository"), checkpoint.get("head")
    immutable_read_key(repo, head, "README.md")
    if not isinstance(confirmed_operations, (tuple, list, set, frozenset)) or any(
            not isinstance(k, str) or not k.strip() for k in confirmed_operations):
        raise ValueError("Invalid confirmed operations")
    confirmed = set(confirmed_operations)
    tasks = checkpoint["tasks"]
    if (not isinstance(blocked_tasks, (list, tuple, set, frozenset))
            or any(not isinstance(key, str) or not key.strip() for key in blocked_tasks)):
        raise ValueError("Invalid resource-blocked task IDs")
    blocked = set(blocked_tasks)
    if len(blocked) != len(blocked_tasks) or (blocked and not blocked.issubset(t["id"] for t in tasks)):
        raise ValueError("Invalid resource-blocked task IDs")

    def result(action, task=None):
        return {"action": action, "taskId": task["id"] if task else None}

    hold = checkpoint_time_gate(checkpoint, observed_at)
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
    if confirmed:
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
    if len(ready) == 1:
        return result("EXECUTE", ready[0])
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
        priority = task.get("priority", 50)
        impact = task.get("impact", 50)
        effort = task.get("effort", 1)
        return (-priority, -unlocks[key], -impact, effort, key)

    return result("EXECUTE", min(ready, key=rank))
