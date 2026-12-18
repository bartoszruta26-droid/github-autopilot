"""Read-only projection of wave deferrals; never a source of execution evidence."""
from autopilot.bootstrap import immutable_read_key, validate_branch_name


def collect_deferrals(observations):
    """Match each advisory deferral only against tasks from its own observation."""
    matched, unresolved, seen = [], [], set()
    for observation in observations:
        observation_id = observation["observationId"]
        if not isinstance(observation_id, str) or not observation_id.strip() or observation_id in seen:
            raise ValueError("Distinct observation IDs required")
        seen.add(observation_id)
        plan = observation["plan"]
        if plan.get("execution") != "ADVISORY_ONLY" or not isinstance(plan.get("deferred"), dict):
            raise ValueError("Advisory plan required")
        indexed = {}
        for task in observation["tasks"]:
            task_id = task["taskId"]
            if not isinstance(task_id, str) or not task_id.strip():
                raise ValueError("Task ID required")
            repo = immutable_read_key(task["repository"], task["head"], "README.md")[0]
            branch = task["branch"]
            validate_branch_name(branch)
            indexed.setdefault(task_id, []).append((repo, branch))
        for task_id, reason in plan["deferred"].items():
            if not isinstance(task_id, str) or not isinstance(reason, str):
                raise ValueError("Invalid deferral")
            row = {"observationId": observation_id, "taskId": task_id, "reason": reason}
            options = indexed.get(task_id, [])
            if len(options) == 1:
                repo, branch = options[0]
                matched.append({**row, "repository": repo, "branch": branch})
            else:
                unresolved.append({**row, "mapping": "AMBIGUOUS" if options else "UNKNOWN"})
    return {
        "matched": sorted(matched, key=lambda row: (row["repository"], row["taskId"], row["observationId"])),
        "unresolved": sorted(unresolved, key=lambda row: (row["observationId"], row["taskId"])),
    }


def summarize_deferrals(observations, *, authorized):
    """Return counts of advisory rows without exposing their identities or reasons.

    The caller must establish permission to see the aggregate. Counts describe
    observed rows, so a task deferred in two waves may contribute twice.
    This result is independent from any verified execution totals.
    """
    if authorized is not True:
        raise PermissionError("Advisory report access not authorized")
    result = collect_deferrals(observations)
    return {
        "observationType": "ADVISORY_ONLY",
        "matchedRows": len(result["matched"]),
        "unknownRows": sum(row["mapping"] == "UNKNOWN" for row in result["unresolved"]),
        "ambiguousRows": sum(row["mapping"] == "AMBIGUOUS" for row in result["unresolved"]),
    }
