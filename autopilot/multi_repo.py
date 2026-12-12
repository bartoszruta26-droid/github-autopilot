"""Pure multi-repository planner. No GitHub writes or implicit authorization."""

import re
from .time_budget import observe_budget, observe_retry_after
from .checkpoint import validate_checkpoint, validate_dependencies, MAX_OPERATION_ATTEMPTS, requires_verification


def select_next(projects, last_repository=None, observed_heads=None,
                confirmed_dependencies=(), confirmed_operations=(), execute_keys=None, *, observed_at=None):
    """Select one action. External evidence must be verified by the caller.

    Project entries contain resolved checkpoint objects, not checkpoint paths.
    This planner neither acquires a lock nor marks tasks DONE.
    """
    if not isinstance(projects, list) or not projects:
        raise ValueError("Non-empty authorized project list required")
    if last_repository is not None and not isinstance(last_repository, str):
        raise ValueError("Invalid rotation cursor")
    if observed_heads is None:
        observed_heads = {}
    if not isinstance(observed_heads, dict):
        raise ValueError("Invalid observed HEAD map")
    for collection in (confirmed_dependencies, confirmed_operations):
        if not isinstance(collection, (set, frozenset, list, tuple)) or any(
                not isinstance(x, str) or not x.strip() for x in collection):
            raise ValueError("Invalid confirmed evidence keys")
    confirmed_dependencies = set(confirmed_dependencies)
    confirmed_operations = set(confirmed_operations)
    by_repo = {}
    tasks = {}
    external_tasks = []
    active = []
    operation_keys = set()
    for project in projects:
        if not isinstance(project, dict):
            raise ValueError("Invalid project")
        name, branch, priority = (project.get(k) for k in ("repository", "branch", "priority"))
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", name):
            raise ValueError("Invalid repository")
        key = name.lower()
        if key in by_repo:
            raise ValueError("Duplicate repository")
        if not isinstance(branch, str) or not branch.strip():
            raise ValueError("Invalid branch")
        if type(priority) is not int or not 0 <= priority <= 100:
            raise ValueError("Invalid priority")
        cp = project.get("checkpoint")
        validate_checkpoint(cp)
        if cp.get("repository") != name or cp.get("branch") != branch:
            raise ValueError("Checkpoint identity mismatch")
        if not isinstance(cp.get("head"), str) or not re.fullmatch(r"[a-f0-9]{40}", cp["head"]):
            raise ValueError("Invalid checkpoint HEAD")
        by_repo[key] = project
        for task in cp["tasks"]:
            if "#" in task["id"]:
                raise ValueError("Reserved delimiter in task ID")
            operation_key = task.get("operationKey")
            if operation_key is not None:
                if operation_key in operation_keys:
                    raise ValueError("Duplicate operationKey across projects")
                operation_keys.add(operation_key)
            task_key = key + "#" + task["id"]
            if task.get("externalDependsOn"):
                external_tasks.append(task)
            tasks[task_key] = task
            if task["state"] == "ACTIVE":
                active.append((key, task))
    # Each checkpoint already validated its local graph. Only cross-project
    # edges can introduce an unknown dependency or cycle at this point.
    if external_tasks:
        graph = []
        for key, project in by_repo.items():
            prefix = key + "#"
            for task in project["checkpoint"]["tasks"]:
                deps = [prefix + dep for dep in task["dependsOn"]]
                deps.extend(task.get("externalDependsOn", ()))
                graph.append({"id": prefix + task["id"], "dependsOn": deps})
        validate_dependencies(graph)
    if execute_keys is not None:
        if not isinstance(execute_keys, (set, frozenset, list, tuple)) or any(not isinstance(k, str) or k not in tasks for k in execute_keys):
            raise ValueError("Invalid execution admission keys")
        execute_keys = set(execute_keys)
    if len(active) > 1:
        raise ValueError("Only one ACTIVE task across projects")
    for task in external_tasks:
        if task["state"] in {"ACTIVE", "VERIFY", "DONE"} and any(
                tasks[d]["state"] != "DONE" for d in task["externalDependsOn"]):
            raise ValueError("Started task depends on unfinished project task")
    heads = {}
    for key, sha in observed_heads.items():
        if not isinstance(key, str) or key.lower() not in by_repo or key.lower() in heads:
            raise ValueError("Unknown or duplicate observed repository")
        if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha):
            raise ValueError("Invalid observed HEAD")
        heads[key.lower()] = sha

    def result(action, repo=None, task=None):
        return {"action": action,
                "repository": by_repo[repo]["repository"] if repo else None,
                "taskId": task["id"] if task else None}

    def stale(key):
        return key in heads and heads[key] != by_repo[key]["checkpoint"]["head"]

    # Project deadlines constrain their own branches. A pending mutation still
    # requires recovery on its original branch before the portfolio can switch.
    clock_gates = {}
    if observed_at is not None:
        for key, project in by_repo.items():
            budget = project["checkpoint"].get("timeBudget")
            if budget is not None:
                state = observe_budget(budget, observed_at)["state"]
                if state != "RUNNING":
                    clock_gates[key] = state
    if active and active[0][0] in clock_gates:
        key = active[0][0]
        return result(clock_gates[key], key)
    if len(clock_gates) == len(by_repo):
        key = next(iter(clock_gates))
        return result(clock_gates[key], key)

    # All included projects use GitHub; conservatively gate every remote
    # action while any observed provider hold remains active. A different
    # repository is not proof of an independent provider quota.
    holds = {observe_retry_after(p["checkpoint"]["retryAfter"], observed_at)
             for p in projects if "retryAfter" in p["checkpoint"]}
    for gate in ("OBSERVE_CLOCK", "CLOCK_REGRESSED", "WAIT_RETRY_AFTER"):
        if gate in holds:
            return result(gate)

    # Recover unfinished mutation before switching projects.
    if active:
        key, task = active[0]
        if stale(key):
            return result("RECONCILE_HEAD", key)
        if key not in heads:
            return result("OBSERVE_HEAD", key)
        return result("RECONCILE_ACTIVE", key, task)

    # Stable round-robin within priority tiers, starting after saved cursor.
    order = list(by_repo)
    cursor = last_repository.lower() if last_repository else None
    if cursor in order:
        index = order.index(cursor) + 1
        order = order[index:] + order[:index]
    order.sort(key=lambda key: -by_repo[key]["priority"])
    order = [key for key in order if key not in clock_gates]
    for key in order:
        if stale(key):
            return result("RECONCILE_HEAD", key)

    pending = []
    missing_heads = []
    for key in order:
        queue = by_repo[key]["checkpoint"]["tasks"]
        verification = next((t for t in queue if requires_verification(t)), None)
        if verification is not None:
            pending.append((key, verification))
            # Do not change this branch while its evidence is being verified.
            continue
        done = {t["id"] for t in queue if t["state"] == "DONE"}
        ready = []
        known_waiting_for_head = False
        for task in queue:
            known = task.get("operationKey") in confirmed_operations
            if (task["state"] != "READY" and not (task["state"] == "BLOCKED" and known)) or not set(task["dependsOn"]) <= done:
                continue
            if any(tasks[d]["state"] != "DONE" or d not in confirmed_dependencies
                   or stale(d.split("#", 1)[0])
                   for d in task.get("externalDependsOn", [])):
                continue
            if (not known and execute_keys is not None and key + "#" + task["id"] not in execute_keys):
                continue
            if (not known
                    and task.get("attempts", 0) >= MAX_OPERATION_ATTEMPTS):
                continue
            needed = [d.split("#", 1)[0] for d in task.get("externalDependsOn", [])
                      if d.split("#", 1)[0] not in heads]
            if any(repo in clock_gates for repo in needed):
                continue
            if key not in heads:
                needed.insert(0, key)
            if needed:
                missing_heads.extend(needed)
                if known:
                    known_waiting_for_head = True
                continue
            ready.append(task)
        # Reconcile a known effect on this branch before another mutation.
        for task in ready:
            if task.get("operationKey") in confirmed_operations:
                return result("VERIFY_EXISTING", key, task)
        if known_waiting_for_head:
            # Keep this branch unchanged until the known effect can be reconciled.
            # Other projects may still perform independent work.
            continue
        for task in ready:
            if (task["state"] == "READY" and task.get("attempts", 0) < MAX_OPERATION_ATTEMPTS
                    and (execute_keys is None or key + "#" + task["id"] in execute_keys)):
                return result("EXECUTE", key, task)
    if missing_heads:
        return result("OBSERVE_HEAD", missing_heads[0])
    if pending:
        key, task = pending[0]
        if key not in heads:
            return result("OBSERVE_HEAD", key)
        return result("VERIFY_REMOTE", key, task)
    if clock_gates:
        key = next(iter(clock_gates))
        return result(clock_gates[key], key)
    if all(t["state"] == "DONE" for t in tasks.values()):
        for key in order:
            if key not in heads:
                return result("OBSERVE_HEAD", key)
        return result("COMPLETE")
    return result("BLOCKED")
