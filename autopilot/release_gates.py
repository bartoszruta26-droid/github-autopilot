"""Advisory release gates over verified observations; no remote side effects."""
import re

_SHA = re.compile(r"[a-f0-9]{40}")
_NULL_SHA = "0" * 40
_VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
                      r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
                      r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?")


def _sha(value):
    if not isinstance(value, str) or not _SHA.fullmatch(value) or value == _NULL_SHA:
        raise ValueError("Expected full, non-null Git SHA")


def _flag(*values):
    if any(type(x) is not bool for x in values):
        raise ValueError("Expected boolean observations")


def _label(*values):
    if any(not isinstance(x, str) or not x or x != x.strip()
           or not x.isprintable() for x in values):
        raise ValueError("Expected nonempty, printable identity without surrounding whitespace")


def _version(value):
    match = _VERSION.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise ValueError("Expected semantic version")
    parts = match.group(4).split(".") if match.group(4) else []
    if any(p.isdigit() and len(p) > 1 and p[0] == "0" for p in parts):
        raise ValueError("Invalid numeric prerelease identifier")
    # Release outranks prerelease. Numeric identifiers rank before text.
    pre = tuple((0, int(p)) if p.isdigit() else (1, p) for p in parts)
    return (tuple(int(match.group(i)) for i in range(1, 4)), not parts, pre)


def _result(reasons, key="ready"):
    return {key: not reasons, "reasons": reasons}


def merge_gate(*, expected_head, observed_head, reviewed_base, observed_base,
               authorized, mergeable, draft, required_workflows, checks, review):
    """Classify a proposed merge; the caller checks real access and evidence."""
    for sha in (expected_head, observed_head, reviewed_base, observed_base):
        _sha(sha)
    _flag(authorized, mergeable, draft)
    if not isinstance(required_workflows, (list, tuple)) or not required_workflows:
        raise ValueError("Expected required workflow names")
    _label(*required_workflows)
    if len(set(required_workflows)) != len(required_workflows):
        raise ValueError("Duplicate workflow requirements")
    if not isinstance(checks, (list, tuple)) or not isinstance(review, dict):
        raise ValueError("Expected CI and review observations")
    reasons = []
    if not authorized:
        reasons.append("NOT_AUTHORIZED")
    if observed_head != expected_head:
        reasons.append("HEAD_CHANGED")
    if observed_base != reviewed_base:
        reasons.append("BASE_CHANGED")
    if observed_head == observed_base:
        reasons.append("NO_DISTINCT_HEAD")
    if draft or not mergeable:
        reasons.append("PR_NOT_MERGEABLE")
    seen_runs, seen_jobs = set(), set()
    for name in required_workflows:
        rows = [x for x in checks if isinstance(x, dict) and x.get("name") == name]
        if len(rows) != 1:
            reasons.append("MISSING_OR_AMBIGUOUS_WORKFLOW:" + name)
            continue
        row = rows[0]
        ids = row.get("requiredJobIds")
        if (row.get("state") != "PASS" or row.get("headSha") != expected_head
                or type(row.get("runId")) is not int or row["runId"] < 1
                or type(row.get("runAttempt")) is not int or row["runAttempt"] < 1
                or not isinstance(ids, (list, tuple)) or not ids
                or any(type(i) is not int or i < 1 for i in ids)
                or len(set(ids)) != len(ids)):
            reasons.append("CI_UNVERIFIED:" + name)
            continue
        if row["runId"] in seen_runs or seen_jobs.intersection(ids):
            reasons.append("CI_EVIDENCE_REUSED:" + name)
        seen_runs.add(row["runId"])
        seen_jobs.update(ids)
    if (review.get("headSha") != expected_head or review.get("baseSha") != reviewed_base
            or review.get("coverageComplete") is not True
            or review.get("reviewComplete") is not True
            or review.get("hasBlockingFindings") is not False
            or review.get("hasUnresolvedHigh") is not False):
        reasons.append("REVIEW_UNVERIFIED")
    return _result(reasons)


def publication_gate(*, authorized, tested_tree, merged_tree, merge_sha, observed_main,
                     plugin_id, observed_plugin_id, expected_release, observed_release,
                     current_version, candidate_version, package_verified, metadata_preserved):
    """Require the tested tree, a fresh release ID and explicit permission."""
    for sha in (tested_tree, merged_tree, merge_sha, observed_main):
        _sha(sha)
    _flag(authorized, package_verified, metadata_preserved)
    _label(plugin_id, observed_plugin_id, expected_release, observed_release)
    current, candidate = _version(current_version), _version(candidate_version)
    checks = [
        (authorized, "NOT_AUTHORIZED"),
        (tested_tree == merged_tree, "TREE_MISMATCH"),
        (merge_sha == observed_main, "MAIN_CHANGED"),
        (plugin_id == observed_plugin_id, "PLUGIN_ID_MISMATCH"),
        (expected_release == observed_release, "RELEASE_CHANGED"),
        (candidate > current, "VERSION_NOT_INCREASED"),
        (package_verified, "PACKAGE_UNVERIFIED"),
        (metadata_preserved, "METADATA_UNVERIFIED"),
    ]
    return _result([reason for ok, reason in checks if not ok])


def readback_gate(*, plugin_id, observed_plugin_id, expected_version, observed_version,
                  previous_release, returned_release, observed_release, files_match,
                  metadata_preserved):
    """Verify a completed update without treating a retry as proof of success."""
    _label(plugin_id, observed_plugin_id, previous_release, returned_release, observed_release)
    _version(expected_version)
    _version(observed_version)
    _flag(files_match, metadata_preserved)
    checks = [
        (plugin_id == observed_plugin_id, "PLUGIN_ID_MISMATCH"),
        (expected_version == observed_version, "VERSION_MISMATCH"),
        (returned_release != previous_release, "RELEASE_NOT_CHANGED"),
        (returned_release == observed_release, "RELEASE_READBACK_MISMATCH"),
        (files_match, "FILES_UNVERIFIED"),
        (metadata_preserved, "METADATA_UNVERIFIED"),
    ]
    return _result([reason for ok, reason in checks if not ok], key="verified")
