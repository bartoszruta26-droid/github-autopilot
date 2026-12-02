"""Semantic validation for checkpoint task dependencies (development tooling).

The JSON Schema checks document structure; this function rejects graph defects
that cannot be expressed as ordinary JSON Schema constraints.
"""


def validate_dependencies(tasks):
    """Return all task IDs, or raise ValueError for invalid dependency graphs."""
    if not isinstance(tasks, list):
        raise ValueError("Tasks must be a list")
    graph = {}
    for task in tasks:
        if not isinstance(task, dict):
            raise ValueError("Each task must be an object")
        key = task.get("id")
        deps = task.get("dependsOn")
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Task ID must be a non-empty string")
        if key in graph:
            raise ValueError(f"Duplicate task: {key}")
        if not isinstance(deps, list) or any(
            not isinstance(dep, str) or not dep.strip() for dep in deps
        ):
            raise ValueError(f"Dependencies must be non-empty strings: {key}")
        if len(deps) != len(set(deps)):
            raise ValueError(f"Duplicate dependency: {key}")
        graph[key] = set(deps)

    for key, deps in graph.items():
        missing = deps - graph.keys()
        if missing:
            raise ValueError(f"Unknown dependencies for {key}: {sorted(missing)}")

    pending = set(graph)
    resolved = set()
    while pending:
        ready = {key for key in pending if graph[key] <= resolved}
        if not ready:
            raise ValueError("Dependency cycle")
        resolved.update(ready)
        pending.difference_update(ready)
    return resolved


def validate_checkpoint(checkpoint):
    """Validate checkpoint semantics that JSON Schema alone cannot enforce.

    This is auxiliary developer tooling, not ChatGPT plugin execution code.
    Structural schema validation and GitHub HEAD verification are separate.
    """
    if not isinstance(checkpoint, dict):
        raise ValueError("Checkpoint must be an object")
    tasks = checkpoint.get("tasks")
    validate_dependencies(tasks)
    task_by_id = {task["id"]: task for task in tasks}
    active_count = 0
    for task in tasks:
        state = task.get("state")
        if not isinstance(state, str) or state not in {"READY", "ACTIVE", "VERIFY", "DONE", "BLOCKED"}:
            raise ValueError("Unknown task state")
        if state == "ACTIVE":
            active_count += 1
            if active_count > 1:
                raise ValueError("Only one task may be ACTIVE")
        acceptance = task.get("acceptance")
        evidence = task.get("evidence")
        if not isinstance(acceptance, list) or not acceptance or any(
            not isinstance(item, str) or not item.strip() for item in acceptance
        ):
            raise ValueError("Acceptance must contain non-empty criteria")
        if not isinstance(evidence, list) or any(
            not isinstance(item, str) or not item.strip() for item in evidence
        ):
            raise ValueError("Evidence must contain non-empty strings")
        if state == "DONE":
            if len(evidence) < len(acceptance):
                raise ValueError("DONE needs evidence for every acceptance criterion")
            if len(evidence) != len(set(evidence)):
                raise ValueError("DONE needs distinct evidence entries")
            for dep in task["dependsOn"]:
                dependency = task_by_id[dep]
                if dependency.get("state") != "DONE":
                    raise ValueError(f"DONE task depends on unfinished task: {dep}")
    return True
