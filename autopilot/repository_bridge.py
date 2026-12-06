"""Portable repository bootstrap: observed metadata, not host execution.

The instruction source and target repository have independent identities.
An adapter is optional; its metadata is not authority to execute code.
"""
from autopilot.bootstrap import bootstrap_mode, immutable_read_key

CENTRAL_SOURCE = "bartoszruta26-droid/github-autopilot"
ADAPTER_PATH = ".autopilot/config.json"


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
    if fallback_repository is not None:
        # Validate source identity independently of target identity.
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
