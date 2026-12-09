"""Pure developer-side bootstrap decisions; no discovery or authorization side effects."""
import re

# SemVer 2.0.0, including the staged release versions used by AutoPilot.
_NUM = r"(?:0|[1-9][0-9]*)"
_PRE = r"(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
_VERSION = re.compile(
    rf"{_NUM}\.{_NUM}\.{_NUM}(?:-{_PRE}(?:\.{_PRE})*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)
_SHA = re.compile(r"[a-f0-9]{40}")
_REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
# Reject ASCII control characters and Windows separators in Git paths.
_INVALID_PATH_CHAR = re.compile(r"[\x00-\x1f\x7f\\]")



def bootstrap_mode(*, native_version=None, fallback_version=None, fallback_sha=None,
                   github_available=False, repo_access=False, fallback_authorized=False):
    """Classify independently observed evidence, not names or catalog entries.

    The caller must actually read the installed skill or the approved source at
    the immutable commit, and check repository access for the requested action.
    These inputs do not grant rights and are not an automatic host integration.
    """
    for flag in (github_available, repo_access, fallback_authorized):
        if type(flag) is not bool:
            raise ValueError("Availability and authorization flags must be booleans")
    for version in (native_version, fallback_version):
        if version is not None and (not isinstance(version, str) or not _VERSION.fullmatch(version)):
            raise ValueError("Expected observed semantic version")
    if fallback_sha is not None and (not isinstance(fallback_sha, str) or not _SHA.fullmatch(fallback_sha)):
        raise ValueError("Expected immutable fallback commit SHA")
    def result(mode, reason, version=None, sha=None):
        return {"mode": mode, "reason": reason, "version": version, "sourceSha": sha}
    if not github_available:
        return result("BLOCKED", "GITHUB_UNAVAILABLE")
    if not repo_access:
        return result("BLOCKED", "REPOSITORY_ACCESS_UNCONFIRMED")
    if native_version is not None:
        return result("NATIVE", "SKILL_OBSERVED", native_version)
    if fallback_authorized and fallback_version is not None and fallback_sha is not None:
        return result("FALLBACK", "PINNED_SOURCE_OBSERVED", fallback_version, fallback_sha)
    return result("BLOCKED", "NO_VERIFIED_INSTRUCTION_SOURCE")


def immutable_read_key(repository, commit_sha, path):
    """Key for already-authorized immutable file content, never HEAD/CI/PR state."""
    if not isinstance(repository, str) or not _REPO.fullmatch(repository):
        raise ValueError("Invalid repository")
    if any(part in (".", "..") for part in repository.split("/")):
        raise ValueError("Invalid repository")
    if not isinstance(commit_sha, str) or not _SHA.fullmatch(commit_sha):
        raise ValueError("A full immutable commit SHA is required")
    if (not isinstance(path, str) or not path or _INVALID_PATH_CHAR.search(path) or
            any(part in ("", ".", "..") for part in path.split("/"))):
        raise ValueError("Expected normalized relative file path")
    return (repository.lower(), commit_sha, path)


def validate_branch_name(value):
    """Validate a literal Git branch name, never expand checkout/revision syntax."""
    if (not isinstance(value, str) or not value or value == "HEAD"
            or value.startswith("-") or value.endswith(".")
            or ".." in value or "@{" in value
            or any(ord(ch) <= 32 or ord(ch) == 127 or ch in "~^:?*[\\" for ch in value)
            or any(not part or part.startswith(".") or part.endswith(".lock")
                   for part in value.split("/"))):
        raise ValueError("Invalid literal branch name")
    return value
