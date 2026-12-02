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
