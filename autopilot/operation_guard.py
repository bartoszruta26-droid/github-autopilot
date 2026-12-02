"""Advisory gates for scoped writes and evidence checks."""
import re
from autopilot.bootstrap import immutable_read_key


def _flags(*values):
    if any(type(x) is not bool for x in values):
        raise ValueError("Expected boolean observations")


def preflight(*, repository, branch, planned_head, observed_head, authorized,
              mode, allowed_paths, changed_paths, rules_reviewed):
    """Check declared scope and evidence. The caller verifies real permissions."""
    _flags(authorized, rules_reviewed)
    if not isinstance(branch, str) or not branch.strip():
        raise ValueError("Invalid branch")
    immutable_read_key(repository, planned_head, "AGENTS.md")
    if observed_head is not None:
        immutable_read_key(repository, observed_head, "AGENTS.md")
    if not isinstance(mode, str) or mode not in {"ASK","PLAN","ARCHITECT","ACT","EDIT","AUTO"}:
        raise ValueError("Invalid mode")
    if not isinstance(allowed_paths, (list, tuple)) or not isinstance(changed_paths, (list, tuple)):
        raise ValueError("Invalid path scope")
    for path in list(allowed_paths) + list(changed_paths):
        immutable_read_key(repository, planned_head, path)
    checks = [
        (authorized, "NOT_AUTHORIZED"),
        (mode in {"ACT","EDIT"}, "NOT_WRITE_PHASE"),
        (observed_head == planned_head, "HEAD_UNCONFIRMED_OR_CHANGED"),
        (rules_reviewed, "RULES_NOT_REVIEWED"),
        (bool(changed_paths) and all(any(p == s or p.startswith(s + "/")
             for s in allowed_paths) for p in changed_paths), "OUTSIDE_SCOPE"),
    ]
    failed = [reason for ok, reason in checks if not ok]
    return {"ready": not failed, "reasons": failed}


def verify_write(*, commit_sha, observed_commit, content_match, diff_in_scope,
                 tests_required, ci_head=None, ci_status=None):
    """Require independent readback and matching CI when tests are required."""
    _flags(content_match, diff_in_scope, tests_required)
    for sha in (commit_sha, observed_commit, ci_head):
        if sha is not None and (not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha)):
            raise ValueError("Invalid commit SHA")
    if commit_sha is None:
        raise ValueError("Expected committed SHA")
    if ci_status not in (None, "success", "failure", "pending", "queued", "in_progress",
                         "cancelled", "skipped", "timed_out", "neutral", "action_required"):
        raise ValueError("Invalid CI observation")
    reasons = []
    if observed_commit != commit_sha:
        reasons.append("COMMIT_UNCONFIRMED")
    if not content_match:
        reasons.append("CONTENT_MISMATCH")
    if not diff_in_scope:
        reasons.append("DIFF_OUTSIDE_SCOPE")
    if tests_required and (ci_head != commit_sha or ci_status != "success"):
        reasons.append("CI_NOT_VERIFIED")
    elif ci_head == commit_sha and ci_status not in (None, "success"):
        reasons.append("CI_NOT_VERIFIED")
    return {"verified": not reasons, "reasons": reasons}
