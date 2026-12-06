"""Advisory classification of historical PR paths from observed immutable trees.

No fetch, merge, write, or semantic-equivalence claim. The caller must verify
repository access, commit-to-tree bindings, ancestry, and complete inventories.
A UNIQUE row is a candidate for review, not authority to overlay it.
"""
from autopilot.bootstrap import immutable_read_key
from autopilot.repo_map import _excluded

MAX_ENTRIES = 20000
MAX_PATH_CHARS = 8 * 1024 * 1024
REGULAR = {("blob", "100644"), ("blob", "100755")}
KINDS = REGULAR | {("blob", "120000"), ("commit", "160000"), ("tree", "040000")}


def _snapshot(row):
    fields = {"repository", "commitSha", "treeSha", "truncated", "entries"}
    if not isinstance(row, dict) or set(row) != fields or row["truncated"] is not False:
        raise ValueError("Complete explicit tree snapshot required")
    repo, commit, _ = immutable_read_key(row["repository"], row["commitSha"], "README.md")
    tree = immutable_read_key(repo, row["treeSha"], "README.md")[1]
    entries = row["entries"]
    if not isinstance(entries, (list, tuple)) or len(entries) > MAX_ENTRIES:
        raise ValueError("Invalid bounded tree inventory")
    all_entries, leaves, directories = {}, {}, set()
    chars = 0
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Invalid tree entry")
        path = entry.get("path")
        immutable_read_key(repo, commit, path)
        chars += len(path)
        if len(path) > 4096 or path.count("/") >= 128 or chars > MAX_PATH_CHARS:
            raise ValueError("Tree path budget exceeded")
        if path in all_entries:
            raise ValueError("Duplicate tree path")
        kind, mode = entry.get("type"), entry.get("mode")
        if not isinstance(kind, str) or not isinstance(mode, str) or (kind, mode) not in KINDS:
            raise ValueError("Invalid tree entry kind or mode")
        sha = immutable_read_key(repo, entry.get("sha"), path)[1]
        identity = (kind, mode, sha)
        all_entries[path] = identity
        if kind == "tree":
            directories.add(path)
        else:
            leaves[path] = identity
        parent = path.rpartition("/")[0]
        while parent:
            directories.add(parent)
            parent = parent.rpartition("/")[0]
    if leaves.keys() & directories:
        raise ValueError("Non-tree ancestor in tree inventory")
    return repo, commit, tree, all_entries, leaves, directories


def classify_changes(base, candidate, main, *, authorized):
    """Classify exact leaf identities; modified directories follow their leaves.

    Truncated trees cannot establish absence. Identical commit/tree identities
    must have identical inventories. Unique paths with directory/file conflicts
    or nonregular/protected content are never proposed for mechanical recovery.
    """
    if type(authorized) is not bool:
        raise ValueError("Explicit current authorization required")
    if not authorized:
        raise PermissionError("Tree reconciliation not authorized")
    snapshots = [_snapshot(row) for row in (base, candidate, main)]
    repo = snapshots[0][0]
    commits, trees = {}, {}
    for name, commit, tree, entries, _, _ in snapshots:
        if name != repo:
            raise ValueError("Foreign repository tree snapshot")
        if commit in commits and commits[commit] != tree:
            raise ValueError("Inconsistent commit tree identity")
        if tree in trees and trees[tree] != entries:
            raise ValueError("Inconsistent immutable tree inventory")
        commits[commit], trees[tree] = tree, entries
    a, b, c = snapshots
    before, proposed, current = a[4], b[4], c[4]
    def metadata(value):
        if value is None:
            return None
        return dict(zip(("type", "mode", "sha"), value))
    rows = []
    for path in sorted(before.keys() | proposed.keys()):
        old, new, now = before.get(path), proposed.get(path), current.get(path)
        if old == new:
            continue
        if now == new:
            status = "ALREADY_INTEGRATED"
        elif now != old:
            status = "CONFLICT"
        elif (_excluded(path) or path.casefold() in {".github", ".gitignore"}
              or path.casefold().startswith(".github/")):
            status = "REVIEW_PROTECTED"
        elif new is None:
            status = "REVIEW_DELETE"
        elif new[:2] not in REGULAR or old is not None and old[:2] not in REGULAR:
            status = "REVIEW_NONREGULAR"
        else:
            parent = path.rpartition("/")[0]
            conflict = path in c[5]
            while parent and not conflict:
                conflict = parent in current
                parent = parent.rpartition("/")[0]
            status = "CONFLICT" if conflict else "UNIQUE"
        rows.append({"path": path, "state": status, "base": metadata(old),
                     "candidate": metadata(new), "main": metadata(now)})
    return {"repository": repo, "baseCommit": a[1], "baseTree": a[2],
            "candidateCommit": b[1], "candidateTree": b[2],
            "mainCommit": c[1], "mainTree": c[2], "changes": rows,
            "mergeAuthorized": False, "semanticEquivalenceVerified": False}
