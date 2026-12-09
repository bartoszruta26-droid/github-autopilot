"""Bounded repository metadata map from a caller-verified immutable Git tree.

No network, file reads, symbol extraction or authorization side effects.
Inspired by Aider and Repomix; original implementation.
"""
from heapq import nsmallest

from autopilot.bootstrap import immutable_read_key

GENERATED = frozenset({".git", ".gradle", ".idea", ".venv", "venv", "node_modules",
                       "__pycache__", "build", "dist", "target", "coverage", ".autopilot-state"})
SECRET_NAMES = frozenset({"credentials.json", "secrets.json", "id_rsa", "id_ed25519",
                          ".netrc", ".npmrc", ".pypirc", "local.properties", "keystore.properties"})
SECRET_SUFFIXES = frozenset({".pem", ".key", ".p12", ".pfx", ".jks", ".keystore"})

EXCLUDED_COMPONENTS = GENERATED | SECRET_NAMES | {".ssh", ".aws", ".gnupg", ".env"}
SECRET_PREFIXES = tuple(name + "." for name in SECRET_NAMES | {".env"})
SECRET_ENDINGS = tuple(SECRET_SUFFIXES)
SECRET_BACKUP_MARKERS = tuple(suffix + "." for suffix in SECRET_SUFFIXES)


def _in_scope(path, prefixes):
    """Match the whole path or one of its directory ancestors."""
    while path:
        if path in prefixes:
            return True
        path = path.rpartition("/")[0]
    return False


def _excluded(path):
    for part in path.casefold().split("/"):
        if part in EXCLUDED_COMPONENTS:
            return True
        if "." in part and (
            part.startswith(SECRET_PREFIXES)
            or part.endswith(SECRET_ENDINGS)
            or any(marker in part for marker in SECRET_BACKUP_MARKERS)
        ):
            return True
    return False


def build_map(repository, head, entries, *, focus=(), scope=(), max_files=100,
              truncated=False):
    """Select metadata, never file content; input observations must be verified.

    max_files is a path count, not a token budget. treeComplete describes the
    supplied tree's truncation flag, not proof of repository-wide coverage.
    """
    repo, _, _ = immutable_read_key(repository, head, "README.md")
    if type(max_files) is not int or not 1 <= max_files <= 1000:
        raise ValueError("Invalid path budget")
    if type(truncated) is not bool or not isinstance(entries, (list, tuple)):
        raise ValueError("Invalid tree observations")
    if not isinstance(focus, (list, tuple)) or any(
            not isinstance(term, str) or not term.strip() for term in focus):
        raise ValueError("Invalid focus terms")
    if not isinstance(scope, (list, tuple)):
        raise ValueError("Invalid path scope")
    for prefix in scope:
        immutable_read_key(repo, head, prefix)
    prefixes = frozenset(scope)
    terms = set(term.strip().casefold() for term in focus)
    seen, candidates, non_tree_paths = set(), [], set()
    excluded = non_regular = outside = 0
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Invalid tree entry")
        path = entry.get("path")
        immutable_read_key(repo, head, path)
        if path in seen:
            raise ValueError("Duplicate tree path")
        seen.add(path)
        if entry.get("type") != "tree" or entry.get("mode") != "040000":
            non_tree_paths.add(path)
        if entry.get("type") != "blob" or entry.get("mode") not in ("100644", "100755"):
            non_regular += 1
            continue
        if prefixes and not _in_scope(path, prefixes):
            outside += 1
            continue
        if _excluded(path):
            excluded += 1
            continue
        size = entry.get("size")
        if size is not None and (type(size) is not int or size < 0):
            raise ValueError("Invalid blob size")
        sha = entry.get("sha")
        immutable_read_key(repo, sha, path)
        folded_path = path.casefold() if terms else path
        score = sum(term in folded_path for term in terms)
        candidates.append((-score, path, sha, size))
    # Recursive tree responses may omit ancestors, but supplied ancestors
    # cannot be regular files, symlinks or submodules.
    for path in seen:
        parent = path.rpartition("/")[0]
        while parent:
            if parent in non_tree_paths:
                raise ValueError("Non-tree ancestor in Git tree")
            parent = parent.rpartition("/")[0]
    # Unique paths break every score tie before sha or size is compared.
    files = [{"path": path, "blobSha": sha, "size": size}
             for _, path, sha, size in nsmallest(max_files, candidates)]
    return {"repository": repo, "head": head, "treeComplete": not truncated,
            "files": files,
            "excluded": excluded, "nonRegular": non_regular, "outsideScope": outside,
            "omittedByBudget": max(0, len(candidates) - max_files),
            "observedEntries": len(entries)}
