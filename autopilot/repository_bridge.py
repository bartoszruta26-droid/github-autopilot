"""Portable repository bootstrap: observed metadata, not host execution.

The instruction source and target repository have independent identities.
An adapter is optional; its metadata is not authority to execute code.
"""
import json
from autopilot.bootstrap import bootstrap_mode, immutable_read_key
from autopilot.immutable_cache import git_blob_sha

CENTRAL_SOURCE = "bartoszruta26-droid/github-autopilot"
ADAPTER_PATH = ".autopilot/config.json"


def resolve_chat_target(requested, candidates, *, complete, owner=None):
    """Select an exact observed GitHub identity, never a fuzzy or backup match.

    A short name without a confirmed owner needs a complete inventory of
    matching candidates. An explicit owner/name can be verified directly.
    The returned action is an access probe, not proof of authorization.
    """
    import re
    def part(value):
        return (isinstance(value, str) and value not in (".", "..")
                and re.fullmatch(r"[A-Za-z0-9_.-]+", value) is not None)

    if type(complete) is not bool or not isinstance(candidates, (list, tuple)):
        raise ValueError("Explicit candidate inventory and completeness required")
    if not isinstance(requested, str):
        raise ValueError("Expected repository name")
    parts = requested.split("/")
    if len(parts) not in (1, 2) or not all(part(x) for x in parts):
        raise ValueError("Expected literal short name or owner/repository")
    if owner is not None and not part(owner):
        raise ValueError("Invalid confirmed owner")
    if len(parts) == 2 and owner is not None and parts[0].lower() != owner.lower():
        raise ValueError("Explicit owner conflicts with target")
    matches = {}
    exact = requested.lower() if len(parts) == 2 else (
        owner.lower() + "/" + requested.lower() if owner is not None else None)
    for candidate in candidates:
        if not isinstance(candidate, str):
            raise ValueError("Invalid candidate identity")
        components = candidate.split("/")
        if len(components) != 2 or not all(part(x) for x in components):
            raise ValueError("Invalid candidate identity")
        key = candidate.lower()
        if (key == exact if exact is not None else components[1].lower() == requested.lower()):
            matches.setdefault(key, candidate)
    def result(action, repo=None):
        return {"action": action, "repository": repo,
                "matchingCount": len(matches), "accessVerified": False}

    if len(matches) > 1:
        return result("REVIEW_SCOPE")
    if len(matches) == 1 and (exact is not None or complete):
        return result("VERIFY_TARGET_ACCESS", next(iter(matches.values())))
    if not complete:
        return result("OBSERVE_TARGETS")
    return result("TARGET_NOT_FOUND")


def bind_chat_scope(*, repository, branch, session_id, observed_head,
                    authorized, checkpoint=None):
    """Classify a current chat's explicitly resolved logical target.

    The caller observes access and HEAD for this repository and branch.
    Session IDs are logical run identifiers, not inferred host IDs. A new
    chat must not adopt a checkpoint simply because it has the same task
    name or source plugin. No remote I/O or authorization is performed.
    """
    from autopilot.concurrency import session_state_key
    from autopilot.checkpoint import validate_checkpoint

    if type(authorized) is not bool:
        raise ValueError("Explicit current scope authorization required")
    namespace = session_state_key(repository, branch, session_id)
    if branch.startswith("refs/"):
        raise ValueError("Use a canonical short branch name")
    if observed_head is not None:
        immutable_read_key(repository, observed_head, ADAPTER_PATH)

    def result(action):
        return {"action": action, "repository": repository.lower(),
                "branch": branch, "stateKey": namespace,
                "observedHead": observed_head, "executionVerified": False}

    if not authorized:
        return result("BLOCKED")
    if checkpoint is not None:
        validate_checkpoint(checkpoint)
        if (checkpoint.get("repository", "").lower() != repository.lower()
                or checkpoint.get("branch") != branch
                or checkpoint.get("sessionId") != session_id
                or "head" not in checkpoint):
            return result("REVIEW_SCOPE")
    if observed_head is None:
        return result("OBSERVE_HEAD")
    if checkpoint is None:
        return result("INITIALIZE")
    if checkpoint["head"] != observed_head:
        return result("RECONCILE_HEAD")
    return result("RESUME")


def inspect_adapter(repository, head, entries, *, truncated=False):
    """Classify optional adapter from a pinned, observed Git tree."""
    repo, _, _ = immutable_read_key(repository, head, ADAPTER_PATH)
    if type(truncated) is not bool or not isinstance(entries, (list, tuple)):
        raise ValueError("Invalid tree observations")
    seen = set()
    relevant = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Invalid tree entry")
        path = entry.get("path")
        immutable_read_key(repo, head, path)
        if path in seen:
            raise ValueError("Duplicate tree path")
        seen.add(path)
        if path in (".autopilot", ADAPTER_PATH):
            relevant[path] = entry
    parent = relevant.get(".autopilot")
    config = relevant.get(ADAPTER_PATH)

    def result(status, blob=None):
        return {"repository": repo, "head": head, "status": status,
                "path": ADAPTER_PATH, "blobSha": blob}

    if parent is not None and (parent.get("type"), parent.get("mode")) != ("tree", "040000"):
        return result("ADAPTER_REJECTED")
    if config is not None:
        if (config.get("type"), config.get("mode")) != ("blob", "100644"):
            return result("ADAPTER_REJECTED")
        try:
            immutable_read_key(repo, config.get("sha"), ADAPTER_PATH)
        except ValueError:
            return result("ADAPTER_REJECTED")
        if parent is None:
            return result("UNKNOWN" if truncated else "ADAPTER_REJECTED")
        return result("ADAPTER_PRESENT", config["sha"])
    return result("UNKNOWN" if truncated else "ADAPTER_ABSENT")


def plan_repository_bootstrap(*, target_repository, target_head, entries,
                              truncated=False, native_version=None,
                              fallback_repository=None, fallback_version=None,
                              fallback_sha=None, github_available=False,
                              repo_access=False, fallback_authorized=False,
                              direct_authorized=False):
    """Combine observed capabilities and target metadata without granting rights.

    Caller must independently verify the target HEAD/access, instruction
    identity/version and actual tree provenance. A DIRECT_GITHUB route does
    not claim use of an AutoPilot instruction source. No source code is run.
    """
    for flag in (github_available, repo_access, fallback_authorized, direct_authorized):
        if type(flag) is not bool:
            raise ValueError("Explicit boolean observations required")
    target, _, _ = immutable_read_key(target_repository, target_head, ADAPTER_PATH)
    source = None
    # Native startup has no dependency on deferred fallback metadata.
    # Do not validate or consume an instruction source that is not selected.
    if native_version is not None:
        fallback_repository = fallback_version = fallback_sha = None
    if fallback_repository is not None and fallback_sha is not None:
        # A known source name alone does not establish a pinned fallback.
        source, _, _ = immutable_read_key(fallback_repository,
                                          fallback_sha, "chatgpt-plugin/plugin.json")
    trusted_source = source == CENTRAL_SOURCE and fallback_authorized
    mode = bootstrap_mode(native_version=native_version, fallback_version=fallback_version,
                          fallback_sha=fallback_sha, github_available=github_available,
                          repo_access=repo_access, fallback_authorized=trusted_source)
    if (mode["mode"] == "BLOCKED" and mode["reason"] == "NO_VERIFIED_INSTRUCTION_SOURCE"
            and direct_authorized):
        mode = {"mode": "DIRECT_GITHUB", "reason": "INDEPENDENT_SCOPE_AUTHORIZED",
                "version": None, "sourceSha": None}
    adapter = inspect_adapter(target, target_head, entries, truncated=truncated)
    action = "BLOCKED" if mode["mode"] == "BLOCKED" else "READ_PROJECT_RULES_AND_QUEUE"
    if action != "BLOCKED" and adapter["status"] == "ADAPTER_PRESENT":
        action = "READ_ADAPTER_AND_PROJECT_RULES"
    return {**mode, "sourceRepo": source if mode["mode"] == "FALLBACK" else None,
            "targetRepo": target, "targetHead": target_head, "adapter": adapter,
            "nextAction": action, "executionVerified": False}


MAX_ADAPTER_BYTES = 65536


def load_repository_adapter(repository, head, entries, *, fetch, authorized,
                            truncated=False, max_bytes=MAX_ADAPTER_BYTES):
    """Read optional adapter once from observed immutable metadata.

    The authorized callback (repo, head, path, byte_limit) must itself enforce
    the byte limit before transferring data. This helper verifies the receipt,
    not transport cost, authority, configuration semantics or host execution.
    A verified JSON object remains untrusted project data.
    """
    if type(authorized) is not bool:
        raise ValueError("Explicit current authorization required")
    if not authorized:
        raise PermissionError("Adapter read not authorized")
    if not callable(fetch) or type(max_bytes) is not int or not 1 <= max_bytes <= MAX_ADAPTER_BYTES:
        raise ValueError("Invalid bounded adapter read policy")
    adapter = inspect_adapter(repository, head, entries, truncated=truncated)

    def result(status, calls=0, config=None, size=None):
        return {**adapter, "status": status, "fetchCalls": calls,
                "sizeBytes": size, "config": config,
                "executionVerified": False}

    if adapter["status"] != "ADAPTER_PRESENT":
        return result(adapter["status"])
    size = next(row.get("size") for row in entries if row["path"] == ADAPTER_PATH)
    if size is None:
        return result("ADAPTER_SIZE_UNKNOWN")
    if type(size) is not int or size < 0:
        raise ValueError("Invalid observed adapter size")
    if size > max_bytes:
        return result("ADAPTER_OVER_BUDGET", size=size)
    repo, pinned_head, path = adapter["repository"], adapter["head"], adapter["path"]
    row = fetch(repo, pinned_head, path, max_bytes)
    if row is None:
        return result("ADAPTER_READ_MISSING", calls=1, size=size)
    if (not isinstance(row, dict)
            or set(row) != {"repository", "head", "path", "data", "complete", "regular"}
            or immutable_read_key(row["repository"], row["head"], row["path"])
                != (repo, pinned_head, path)
            or row["complete"] is not True or row["regular"] is not True
            or not isinstance(row["data"], bytes) or len(row["data"]) != size
            or git_blob_sha(row["data"]) != adapter["blobSha"]):
        raise ValueError("Adapter receipt differs from observed immutable source")

    def unique_object(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError("Duplicate adapter JSON key")
            obj[key] = value
        return obj

    def reject_constant(value):
        raise ValueError("Non-finite adapter JSON constant")

    try:
        # Use parse_float to reject overflow (e.g. 1e999) as well as NaN.
        import math
        def finite_float(value):
            number = float(value)
            if not math.isfinite(number):
                raise ValueError("Non-finite adapter JSON number")
            return number
        config = json.loads(row["data"].decode("utf-8"), object_pairs_hook=unique_object,
                            parse_constant=reject_constant, parse_float=finite_float)
    except (ValueError, RecursionError):
        return result("ADAPTER_INVALID_JSON", calls=1, size=size)
    if not isinstance(config, dict):
        return result("ADAPTER_INVALID_JSON", calls=1, size=size)
    return result("ADAPTER_VERIFIED", calls=1, config=config, size=size)
