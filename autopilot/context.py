"""Deterministic metadata-only context selection; no host context mutation."""
from itertools import chain
from autopilot.bootstrap import immutable_read_key
from autopilot.repo_map import _excluded, _in_scope


def select_context(repository, head, entries, *, budget_bytes, scope=(),
                   required_paths=()):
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
    prefixes = frozenset(scope)
    if not isinstance(required_paths, (list, tuple)):
        raise ValueError("Invalid required paths")
    expected = set()
    for path in required_paths:
        immutable_read_key(repo, head, path)
        if path in expected:
            raise ValueError("Duplicate required path")
        expected.add(path)
    seen, required, optional, omitted = set(), [], [], []
    current_paths, non_tree_paths = set(), set()
    blocked = False
    required_bytes = 0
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
        must = must or path in expected
        reason = None
        same_repository = ("repository" not in entry or
                           immutable_read_key(entry["repository"], head, path)[0] == repo)
        if same_repository and entry["head"] == head:
            current_paths.add(path)
            if entry.get("type") != "tree" or entry.get("mode") != "040000":
                non_tree_paths.add(path)
        if not same_repository:
            reason = "FOREIGN_REPOSITORY"
        elif ("mode" in entry and entry["mode"] not in ("100644", "100755")
              or "type" in entry and entry["type"] != "blob"):
            reason = "NON_REGULAR_SOURCE"
        elif entry["head"] != head:
            reason = "STALE_HEAD"
        elif prefixes and not _in_scope(path, prefixes):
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
        if must:
            required.append(clean)
            required_bytes += size
        else:
            optional.append(clean)
    # Only current, same-repository metadata can contradict the tree.
    for path in current_paths:
        parent = path.rpartition("/")[0]
        while parent:
            if parent in non_tree_paths:
                raise ValueError("Non-tree ancestor in context metadata")
            parent = parent.rpartition("/")[0]
    for path in expected - seen:
        blocked = True
        omitted.append({"path": path, "reason": "MISSING_REQUIRED", "required": True})
    over_budget = required_bytes > budget_bytes
    blocked = blocked or over_budget
    selected, used = [], 0
    if blocked:
        required_reason = "REQUIRED_BUDGET" if over_budget else "BLOCKED_REQUIRED"
        omitted.extend({"path": x["path"], "reason": required_reason, "required": True}
                       for x in required)
        omitted.extend({"path": x["path"], "reason": "BLOCKED_REQUIRED", "required": False}
                       for x in optional)
    else:
        rank = lambda x: (-x["priority"], x["size"], x["path"])
        required.sort(key=rank)
        optional.sort(key=rank)
        for x in chain(required, optional):
            if used + x["size"] <= budget_bytes:
                selected.append(x)
                used += x["size"]
            else:
                omitted.append({"path": x["path"], "reason": "BUDGET", "required": x["required"]})
    return {"repository": repo, "head": head, "ready": not blocked,
            "budgetBytes": budget_bytes, "usedBytes": used, "selected": selected,
            "omitted": sorted(omitted, key=lambda x: x["path"])}
