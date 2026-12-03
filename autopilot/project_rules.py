"""Locate project guidance from an observed immutable Git tree."""
from autopilot.bootstrap import immutable_read_key


def resolve_rules(repository, head, changed_paths, entries, *, truncated=False):
    """Return candidate guidance paths, never interpret them as authority."""
    repo, _, _ = immutable_read_key(repository, head, "AGENTS.md")
    if type(truncated) is not bool or not isinstance(entries, (list, tuple)):
        raise ValueError("Invalid tree observations")
    if not isinstance(changed_paths, (list, tuple)) or not changed_paths:
        raise ValueError("Expected target paths")
    roots = {""}
    for path in changed_paths:
        immutable_read_key(repo, head, path)
        parts = path.split("/")[:-1]
        roots.update("/".join(parts[:i]) for i in range(1, len(parts)+1))
    candidates = {root + "/AGENTS.md" if root else "AGENTS.md" for root in roots}
    candidates.update({".clinerules", "CONTRIBUTING.md"})
    seen, rules, rejected = set(), [], []
    non_tree_paths = set()
    for row in entries:
        if not isinstance(row, dict):
            raise ValueError("Invalid tree entry")
        path = row.get("path")
        immutable_read_key(repo, head, path)
        if path in seen:
            raise ValueError("Duplicate tree path")
        seen.add(path)
        if row.get("type") != "tree" or row.get("mode") != "040000":
            non_tree_paths.add(path)
        is_cline = path.startswith(".clinerules/") and path.endswith(".md")
        if path not in candidates and not is_cline:
            continue
        if row.get("type") == "tree" and row.get("mode") == "040000" and path == ".clinerules":
            continue
        if row.get("type") != "blob" or row.get("mode") not in {"100644", "100755"}:
            rejected.append(path)
            continue
        sha = row.get("sha")
        immutable_read_key(repo, sha, path)
        scope = path.rsplit("/", 1)[0] if path.endswith("/AGENTS.md") else ""
        rules.append({"path": path, "blobSha": sha, "scope": scope})
    # A supplied ancestor must be a real tree, independent of entry order.
    for path in seen:
        parent = path.rpartition("/")[0]
        while parent:
            if parent in non_tree_paths:
                raise ValueError("Non-tree ancestor in Git tree")
            parent = parent.rpartition("/")[0]
    rules.sort(key=lambda x: (x["scope"].count("/") + bool(x["scope"]),
                              x["scope"], x["path"]))
    return {"repository": repo, "head": head, "complete": not truncated and not rejected,
            "rules": rules, "rejected": sorted(rejected)}
