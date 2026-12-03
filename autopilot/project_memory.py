"""Scoped, evidence-bound project records, never executable instructions."""
from copy import deepcopy
from autopilot.bootstrap import immutable_read_key, validate_branch_name
from autopilot.repo_map import _excluded

KINDS = {"DECISION", "FACT", "CONSTRAINT", "LESSON"}
VISIBILITIES = {"PUBLIC_SAFE", "PRIVATE"}


def _label(value, limit=2000):
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError("Invalid bounded label")
    return value


def _records(records):
    if not isinstance(records, (list, tuple)):
        raise ValueError("Expected memory records")
    seen, clean = set(), []
    for row in records:
        if not isinstance(row, dict):
            raise ValueError("Invalid record")
        key = _label(row.get("id"), 128)
        if key in seen:
            raise ValueError("Duplicate memory ID")
        seen.add(key)
        kind, visibility = row.get("kind"), row.get("visibility")
        if (not isinstance(kind, str) or kind not in KINDS
                or not isinstance(visibility, str) or visibility not in VISIBILITIES
                or type(row.get("verified")) is not bool):
            raise ValueError("Invalid record classification")
        summary = _label(row.get("summary"))
        branch = validate_branch_name(_label(row.get("branch"), 255))
        repo, head = row.get("repository"), row.get("head")
        repo, _, _ = immutable_read_key(repo, head, "README.md")
        sources = row.get("sources")
        if not isinstance(sources, (list, tuple)) or not sources:
            raise ValueError("Expected source evidence")
        clean_sources, paths = [], set()
        for source in sources:
            if not isinstance(source, dict):
                raise ValueError("Invalid source")
            path, blob = source.get("path"), source.get("blobSha")
            immutable_read_key(repo, blob, path)
            if path in paths or _excluded(path):
                raise ValueError("Duplicate or excluded memory source")
            paths.add(path)
            clean_sources.append({"path": path, "blobSha": blob})
        clean.append({"id": key, "kind": kind, "summary": summary,
                      "repository": repo, "branch": branch, "head": head,
                      "sources": sorted(clean_sources, key=lambda x:x["path"]),
                      "visibility": visibility, "verified": row["verified"]})
    return sorted(clean, key=lambda x:x["id"])


def classify_memory(records, *, repository, branch, head, observed_blobs, authorized):
    """Reuse only records from the same authorized scope and exact observed SHA."""
    repo, _, _ = immutable_read_key(repository, head, "README.md")
    validate_branch_name(_label(branch, 255))
    if type(authorized) is not bool or not isinstance(observed_blobs, dict):
        raise ValueError("Invalid access or observations")
    for path, blob in observed_blobs.items():
        immutable_read_key(repo, blob, path)
    usable, deferred = [], []
    for record in _records(records):
        reason = None
        if not authorized:
            reason = "NOT_AUTHORIZED"
        elif record["repository"] != repo or record["branch"] != branch:
            reason = "OUTSIDE_SCOPE"
        elif record["head"] != head:
            reason = "STALE_HEAD"
        elif not record["verified"]:
            reason = "UNVERIFIED"
        elif any(s["path"] not in observed_blobs for s in record["sources"]):
            reason = "SOURCE_UNOBSERVED"
        elif any(observed_blobs[s["path"]] != s["blobSha"] for s in record["sources"]):
            reason = "SOURCE_CHANGED"
        if reason:
            # Do not expose private summaries or paths from another scope.
            item = {"reason": reason}
            if reason not in ("NOT_AUTHORIZED", "OUTSIDE_SCOPE"):
                item["id"] = record["id"]
            deferred.append(item)
        else:
            usable.append(deepcopy(record))
    return {"repository": repo, "branch": branch, "head": head,
            "usable": usable, "deferred": deferred}


def prepare_memory(records, *, authorized, destination_visibility, privacy_reviewed,
                   repository=None, branch=None, head=None, observed_blobs=None):
    """Evaluate a proposed write; do not persist data or infer privacy safety."""
    if type(authorized) is not bool or type(privacy_reviewed) is not bool:
        raise ValueError("Expected boolean observations")
    if destination_visibility not in ("PUBLIC", "PRIVATE"):
        raise ValueError("Invalid destination visibility")
    clean = _records(records)
    reasons = []
    if not authorized:
        reasons.append("NOT_AUTHORIZED")
    if not privacy_reviewed:
        reasons.append("PRIVACY_UNREVIEWED")
    if any(not x["verified"] for x in clean):
        reasons.append("UNVERIFIED")
    if destination_visibility == "PUBLIC" and any(x["visibility"] != "PUBLIC_SAFE" for x in clean):
        reasons.append("PRIVATE_RECORD")
    scope = (repository, branch, head, observed_blobs)
    if all(value is None for value in scope):
        reasons.append("SCOPE_UNCONFIRMED")
    elif any(value is None for value in scope):
        raise ValueError("Incomplete destination scope")
    else:
        assessment = classify_memory(
            clean, repository=repository, branch=branch, head=head,
            observed_blobs=observed_blobs, authorized=authorized)
        reasons.extend(sorted({row["reason"] for row in assessment["deferred"]}
                              - set(reasons)))
    return {"ready": not reasons, "reasons": reasons,
            "records": clean if not reasons else []}
