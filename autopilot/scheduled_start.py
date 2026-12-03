"""Plan the next scheduled/delegated startup operation from observed facts.

This is not a host activation API. All observations and authorization must
come from the executor. DIRECT_GITHUB is independent work, not AutoPilot.
"""
from autopilot.bootstrap import bootstrap_mode

_SOURCE = "bartoszruta26-droid/github-autopilot"
_MANIFEST = "chatgpt-plugin/plugin.json"
_SKILL = "chatgpt-plugin/skills/github-batch-operator/SKILL.md"


def scheduled_start_plan(*, github_available, repo_access, native_version=None,
                         fallback_authorized=False, fallback_attempted=False,
                         fallback_version=None, fallback_sha=None,
                         direct_authorized=False, direct_scope_complete=False,
                         target_read=False):
    """Choose one next operation; never infer installation or access.

    repo_access means confirmed access for the requested operation.
    fallback_attempted records a completed actual source read attempt, not a
    text mention or a catalog check. target_read means actual HEAD and target
    state were read; it is not evidence of a write.
    """
    for flag in (github_available, repo_access, fallback_authorized,
                 fallback_attempted, direct_authorized, direct_scope_complete,
                 target_read):
        if type(flag) is not bool:
            raise ValueError("Expected explicit boolean observations")
    if (fallback_version is not None or fallback_sha is not None) and not fallback_attempted:
        raise ValueError("Fallback evidence requires an actual source read")
    base = bootstrap_mode(native_version=native_version, fallback_version=fallback_version,
             fallback_sha=fallback_sha, github_available=github_available,
             repo_access=repo_access, fallback_authorized=fallback_authorized)
    if base["reason"] in ("GITHUB_UNAVAILABLE", "REPOSITORY_ACCESS_UNCONFIRMED"):
        return {**base, "nextAction": "STOP_DEPENDENT_WORK"}
    if base["mode"] == "BLOCKED":
        if fallback_authorized and not fallback_attempted:
            return {**base, "mode": "PENDING", "nextAction": "READ_FALLBACK_SOURCE",
                    "sourceRepository": _SOURCE, "manifestPath": _MANIFEST,
                    "skillPath": _SKILL}
        if direct_authorized and direct_scope_complete:
            base = {"mode": "DIRECT_GITHUB", "reason": "INDEPENDENT_SCOPE_AUTHORIZED",
                    "version": None, "sourceSha": None}
        else:
            return {**base, "nextAction": "STOP_DEPENDENT_WORK"}
    return {**base, "nextAction": "EXECUTE_NEXT_TASK" if target_read else "READ_TARGET"}


def startup_completion(plan, *, target_read, verified_units, dependent_blocked=False):
    """Distinguish an initialization-only report from completed actual work."""
    if type(target_read) is not bool or type(dependent_blocked) is not bool:
        raise ValueError("Expected explicit observations")
    if type(verified_units) is not int or verified_units < 0:
        raise ValueError("Expected verified task count")
    if not isinstance(plan, dict) or plan.get("nextAction") not in (
            "STOP_DEPENDENT_WORK", "READ_FALLBACK_SOURCE", "READ_TARGET", "EXECUTE_NEXT_TASK"):
        raise ValueError("Invalid startup plan")
    if verified_units and not target_read:
        raise ValueError("Cannot verify target work without target evidence")
    if verified_units:
        return "WORK_VERIFIED"
    if dependent_blocked or plan["nextAction"] == "STOP_DEPENDENT_WORK":
        return "BLOCKED"
    if not target_read:
        return "INITIALIZATION_NOT_ADVANCED"
    return "NO_VERIFIED_WORK"
