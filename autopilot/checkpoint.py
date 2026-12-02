"""Semantic validation for checkpoint task dependencies (development tooling)."""

def validate_dependencies(tasks):
    graph = {}
    for task in tasks:
        key = task["id"]
        if key in graph:
            raise ValueError(f"Duplicate task: {key}")
        graph[key] = set(task["dependsOn"])
    for key, deps in graph.items():
        if deps - graph.keys():
            raise ValueError(f"Unknown dependency: {key}")
    pending = set(graph)
    resolved = set()
    while pending:
        ready = {key for key in pending if graph[key] <= resolved}
        if not ready:
            raise ValueError("Dependency cycle")
        resolved.update(ready)
        pending.difference_update(ready)
    return resolved
