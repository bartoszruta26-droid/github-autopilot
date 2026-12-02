"""Deterministic metadata-only context selection; no host context mutation."""
from autopilot.bootstrap import immutable_read_key
from autopilot.repo_map import _excluded


def select_context(repository, head, entries, *, budget_bytes, scope=()):
    """Reserve required sources first; optional sources use a stable ranking.

    Budget is observed blob bytes, not tokens. No source is read or summarized
    by this helper. The caller must independently verify provenance and access.
    """
    repo, _, _ = immutable_read_key(repository, head, "README.md")
    if type(budget_bytes) is not int or budget_bytes < 0:
        raise ValueError("Invalid byte budget")
    if not isinstance(entries, (list, tuple)) or not isinstance(scope, (list, tuple)):
        raise ValueError("Invalid entries or scope")
    for prefix in scope:
        immutable_read_key(repo, head, prefix)
    seen, required, optional, omitted = set(), [], [], []
    blocked = False
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Invalid context entry")
        path = entry.get("path")
        immutable_read_key(repo, entry.get("head"), path)
        immutable_read_key(repo, entry.get("blobSha"), path)
        if path in seen:
            raise ValueError("Duplicate context path")
        seen.add(path)
        size, priority, must = entry.get("size"), entry.get("priority"), entry.get("required")
        if (size is not None and (type(size) is not int or size < 0)
                or type(priority) is not int or not 0 <= priority <= 100
                or type(must) is not bool):
            raise ValueError("Invalid context metadata")
        reason = None
        if entry["head"] != head:
            reason = "STALE_HEAD"
        elif scope and not any(path == p or path.startswith(p + "/") for p in scope):
            reason = "OUTSIDE_SCOPE"
        elif _excluded(path):
            reason = "EXCLUDED_PATH"
        elif size is None:
            reason = "UNKNOWN_SIZE"
        if reason:
            omitted.append({"path": path, "reason": reason, "required": must})
            blocked = blocked or must
            continue
        clean = {"path": path, "blobSha": entry["blobSha"], "size": size,
                 "priority": priority, "required": must}
        (required if must else optional).append(clean)
    rank = lambda x: (-x["priority"], x["size"], x["path"])
    required.sort(key=rank)
    optional.sort(key=rank)
    if sum(x["size"] for x in required) > budget_bytes:
        blocked = True
        omitted.extend({"path": x["path"], "reason": "REQUIRED_BUDGET", "required": True}
                       for x in required)
    selected, used = [], 0
    if blocked:
        recorded = {x["path"] for x in omitted}
        omitted.extend({"path": x["path"], "reason": "BLOCKED_REQUIRED", "required": x["required"]}
                       for x in required + optional if x["path"] not in recorded)
    else:
        for x in required + optional:
            if used + x["size"] <= budget_bytes:
                selected.append(x)
                used += x["size"]
            else:
                omitted.append({"path": x["path"], "reason": "BUDGET", "required": x["required"]})
    return {"repository": repo, "head": head, "ready": not blocked,
            "budgetBytes": budget_bytes, "usedBytes": used, "selected": selected,
            "omitted": sorted(omitted, key=lambda x: x["path"])}
