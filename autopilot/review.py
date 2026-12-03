"""Deterministic review triage, not a source-code analyzer or authorization gate."""
import re

SEVERITY = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
CATEGORIES = frozenset({"CORRECTNESS", "SECURITY", "RELIABILITY", "PERFORMANCE",
                        "MAINTAINABILITY", "TEST_COVERAGE", "STYLE", "DOCUMENTATION"})


def _sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{40}", value):
        raise ValueError("Expected full commit SHA")


def _path(value):
    if (not isinstance(value, str) or not value or "\\" in value
            or any(ord(c) < 32 or ord(c) == 127 for c in value)
            or any(p in ("", ".", "..") for p in value.split("/"))):
        raise ValueError("Expected normalized relative path")


def _label(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected nonempty label")


def review_plan(expected_head, findings, *, changed_paths, coverage_complete=False,
                reviewed_paths=None, base_head=None):
    """Deduplicate observed findings, retaining evidence and review limitations.

    The caller verifies the diff, scope, coverage, evidence and authorization.
    No source is inspected here and no finding is automatically repaired.
    """
    _sha(expected_head)
    if type(coverage_complete) is not bool:
        raise ValueError("Invalid coverage observation")
    if not isinstance(changed_paths, (list, tuple)) or not isinstance(findings, (list, tuple)):
        raise ValueError("Expected path and finding lists")
    for path in changed_paths:
        _path(path)
    scope = set(changed_paths)
    if len(scope) != len(changed_paths):
        raise ValueError("Duplicate changed paths")
    if base_head is not None:
        _sha(base_head)
    if reviewed_paths is None:
        reviewed = set()
    else:
        if not isinstance(reviewed_paths, (list, tuple)):
            raise ValueError("Expected reviewed path list")
        for path in reviewed_paths:
            _path(path)
        reviewed = set(reviewed_paths)
        if len(reviewed) != len(reviewed_paths) or not reviewed <= scope:
            raise ValueError("Duplicate or outside-scope reviewed paths")
    missing = sorted(scope - reviewed)
    complete = coverage_complete and reviewed_paths is not None and not missing
    seen, groups, deferred = set(), {}, []
    for row in findings:
        if not isinstance(row, dict):
            raise ValueError("Expected finding")
        key, head, path, line = (row.get(k) for k in ("id", "head", "path", "line"))
        severity, category, summary = (row.get(k) for k in ("severity", "category", "summary"))
        evidence, confirmed = row.get("evidence"), row.get("confirmed")
        _label(key)
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in key):
            raise ValueError("Invalid finding identity")
        _sha(head)
        _path(path)
        _label(summary)
        if key in seen:
            raise ValueError("Duplicate finding ID")
        seen.add(key)
        if line is not None and (type(line) is not int or line < 1):
            raise ValueError("Invalid source line")
        if (not isinstance(severity, str) or severity not in SEVERITY
                or not isinstance(category, str) or category not in CATEGORIES
                or type(confirmed) is not bool):
            raise ValueError("Invalid finding classification")
        if not isinstance(evidence, (list, tuple)) or any(
                not isinstance(e, str) or not e.strip() for e in evidence):
            raise ValueError("Invalid evidence")
        if confirmed and not evidence:
            raise ValueError("Confirmed finding requires evidence")
        clean = {"id": key, "head": head, "path": path, "line": line,
                 "severity": severity, "category": category, "summary": summary,
                 "confirmed": confirmed, "evidence": sorted(set(evidence))}
        reason = None
        if head != expected_head:
            reason = "STALE_HEAD"
        elif path not in scope:
            reason = "OUTSIDE_SCOPE"
        elif not confirmed:
            reason = "UNCONFIRMED"
        elif category == "STYLE":
            reason = "STYLE_ONLY"
        if reason:
            deferred.append({**clean, "reason": reason})
            continue
        signature = (path, line, category, " ".join(summary.casefold().split()))
        groups.setdefault(signature, []).append(clean)
    actionable = []
    for rows in groups.values():
        rows.sort(key=lambda x: x["id"])
        merged = dict(rows[0])
        merged["sourceIds"] = [x["id"] for x in rows]
        merged["severity"] = min((x["severity"] for x in rows), key=SEVERITY.get)
        merged["evidence"] = sorted({e for x in rows for e in x["evidence"]})
        actionable.append(merged)

    def rank(row):
        return (SEVERITY[row["severity"]], row["path"], row["line"] or 0, row["id"])
    actionable.sort(key=rank)
    deferred.sort(key=rank)
    unresolved_high = any(SEVERITY[x["severity"]] <= 1 for x in deferred)
    return {"headSha": expected_head, "baseSha": base_head,
            "actionable": actionable, "deferred": deferred,
            "reviewedPaths": sorted(reviewed), "missingPaths": missing,
            "coverageComplete": complete,
            "reviewComplete": complete and not unresolved_high,
            "hasBlockingFindings": any(SEVERITY[x["severity"]] <= 1 for x in actionable),
            "hasUnresolvedHigh": unresolved_high}
