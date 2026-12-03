"""Structural audit of historical test links and separate host records.

This developer tool does not fetch GitHub, verify remote CI, or prove host runs.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
IMPLEMENTATION_TOTAL = 375
HOST_TOTAL = 447
ROW_START = re.compile(r"^\|\s*[Ee](?!-ID\b)")
IMPLEMENTATION_ROW = re.compile(
    r"\| (E\d{2,3}) \| \[(test_[a-z0-9_]+)\.(test_[a-z0-9_]+)\]"
    r"\(https://github\.com/bartoszruta26-droid/github-autopilot/blob/"
    r"([a-f0-9]{40})/tests/(test_[a-z0-9_]+)\.py\) \| CI_TEST_OK \| ([^|]+) \|")
HOST_ROW = re.compile(r"\| (E\d{2,3}) \| ([^|]+) \| ([A-Z_]+) \| ([^|]+) \| ([^|]+) \|")
SUMMARY = re.compile(r"^Łącznie: (\d+) z 375 historycznych scenariuszy .*?; "
                     r"(\d+) pozostaj[ąe] bez takiego wpisu\.", re.MULTILINE)
HOST_STATES = {"NOT_RUN", "PASS", "FAIL", "BLOCKED"}
CANDIDATE_VERSION = "0.39.5"
HOST_IDENTITY = re.compile(
    rf"{re.escape(CANDIDATE_VERSION)} / ([a-f0-9]{{40}}) / "
    r"(CHAT_ANDROID|CHAT_IOS|CHAT_WEB|CHAT_DESKTOP|WORK|UNKNOWN) / "
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)")
EVIDENCE_PLACEHOLDERS = {"", "—", "-", "n/a", "tbd", "not_run", "none", "unknown"}


def _rows(text, pattern):
    if not isinstance(text, str):
        raise ValueError("Expected ledger text")
    for line in text.splitlines():
        if ROW_START.match(line):
            match = pattern.fullmatch(line)
            if not match:
                raise ValueError("Malformed evidence row")
            yield match.groups()


def _identifier(label, maximum, seen):
    number = int(label[1:])
    if not 1 <= number <= maximum or label != f"E{number:02d}" or number in seen:
        raise ValueError("Invalid or duplicate criterion ID")
    seen.add(number)


def audit_ledgers(implementation, host):
    """Report structural counts; recorded host claims need independent evidence."""
    mapped, methods, sources = set(), set(), set()
    for label, module, method, sha, linked_module, limitation in _rows(implementation, IMPLEMENTATION_ROW):
        _identifier(label, IMPLEMENTATION_TOTAL, mapped)
        if module != linked_module or not limitation.strip():
            raise ValueError("Invalid test link or missing evidence limitation")
        methods.add((module, method))
        sources.add(sha)
    summaries = SUMMARY.findall(implementation)
    if len(summaries) != 1 or tuple(map(int, summaries[0])) != (
            len(mapped), IMPLEMENTATION_TOTAL - len(mapped)):
        raise ValueError("Implementation count does not match rows")
    host_ids, not_run = set(), 0
    for label, criterion, state, identity, evidence in _rows(host, HOST_ROW):
        _identifier(label, HOST_TOTAL, host_ids)
        if not criterion.strip() or state not in HOST_STATES:
            raise ValueError("Invalid host criterion or status")
        identity, evidence = identity.strip(), evidence.strip()
        if state == "NOT_RUN":
            if (identity, evidence) != ("—", "—"):
                raise ValueError("NOT_RUN cannot carry a completion claim")
            not_run += 1
        else:
            match = HOST_IDENTITY.fullmatch(identity)
            if (not match or evidence.casefold() in EVIDENCE_PLACEHOLDERS
                    or any(ord(ch) < 32 or ord(ch) == 127 for ch in evidence)):
                raise ValueError("Reported host status requires candidate identity and evidence")
            _, environment, timestamp = match.groups()
            if environment == "UNKNOWN" and state != "BLOCKED":
                raise ValueError("Unknown environment cannot prove host execution")
            try:
                datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ")
            except ValueError as exc:
                raise ValueError("Invalid host observation UTC timestamp") from exc
    if host_ids != set(range(1, HOST_TOTAL + 1)):
        raise ValueError("Incomplete host criterion inventory")
    return {"implementation": {"mapped": len(mapped), "unmapped": IMPLEMENTATION_TOTAL - len(mapped),
            "distinctMethods": len(methods), "sourceCommits": sorted(sources),
            "unmappedIds": [f"E{i:02d}" for i in range(1, IMPLEMENTATION_TOTAL + 1) if i not in mapped]},
            "host": {"total": HOST_TOTAL, "notRun": not_run, "reported": HOST_TOTAL - not_run}}


def audit_gap_plan(plan, implementation):
    """Check that the documented groups partition the actual unmapped IDs.

    Completed local groups remain visible for traceability. This is a
    structural check, not an assessment of host evidence or group semantics.
    """
    if not isinstance(plan, str) or not isinstance(implementation, dict):
        raise ValueError("Invalid gap plan or implementation report")
    missing = implementation.get("unmappedIds")
    if not isinstance(missing, list) or type(implementation.get("unmapped")) is not int \
            or type(implementation.get("mapped")) is not int:
        raise ValueError("Invalid implementation report")
    expected = set()
    for label in missing:
        if not isinstance(label, str) or not re.fullmatch(r"E[0-9]{2,3}", label):
            raise ValueError("Invalid unmapped ID")
        _identifier(label, IMPLEMENTATION_TOTAL, expected)
    if (len(expected) != implementation["unmapped"]
            or implementation["mapped"] + len(expected) != IMPLEMENTATION_TOTAL):
        raise ValueError("Inconsistent implementation report")
    groups, seen, pending, completed = {}, set(), set(), set()
    pending_groups = {}
    active = None
    for raw in plan.splitlines():
        line = raw.strip()
        if line.startswith("### "):
            if active is not None:
                raise ValueError("Gap group missing ID list")
            match = re.fullmatch(
                r"### ([HM][1-9][0-9]*) — .+ \(([1-9][0-9]*)(, powiązania wykonane)?\)", line)
            if not match:
                raise ValueError("Malformed gap group")
            key, count, done = match.groups()
            if key in groups or (done and not key.startswith("M")):
                raise ValueError("Invalid or duplicate gap group")
            active = (key, int(count), bool(done))
        elif line.startswith("**ID:**"):
            match = re.fullmatch(r"\*\*ID:\*\* (E[0-9]{2,3}(?:, E[0-9]{2,3})*)\.", line)
            if active is None or not match:
                raise ValueError("Invalid or ungrouped gap ID list")
            key, count, done = active
            labels = match.group(1).split(", ")
            if len(labels) != count:
                raise ValueError("Gap group count mismatch")
            for label in labels:
                _identifier(label, IMPLEMENTATION_TOTAL, seen)
                (completed if done else pending).add(int(label[1:]))
            groups[key] = count
            if not done:
                pending_groups[key] = labels
            active = None
    if active is not None or not groups or pending != expected or completed & expected:
        raise ValueError("Gap plan does not match unmapped criteria")
    return {"unmapped": len(pending), "completedLocal": len(completed),
            "groups": groups, "pendingGroupIds": pending_groups}


RUNBOOK_ROW = re.compile(r"\| (E[0-9]{2,3}) \| (H[1-9][0-9]*) \| ([^|]+) \| ([^|]+) \|")


def audit_host_runbook(document, plan, implementation):
    """Match planned host procedures to the remaining H groups, not host results."""
    gap_report = audit_gap_plan(plan, implementation)
    expected = {label: group for group, labels in gap_report["pendingGroupIds"].items()
                if group.startswith("H") for label in labels}
    observed, seen = {}, set()
    for label, group, procedure, evidence in _rows(document, RUNBOOK_ROW):
        _identifier(label, IMPLEMENTATION_TOTAL, seen)
        if any(value.strip().casefold() in EVIDENCE_PLACEHOLDERS
               or any(ord(ch) < 32 or ord(ch) == 127 for ch in value)
               for value in (procedure, evidence)):
            raise ValueError("Missing or invalid runbook procedure or evidence requirement")
        observed[label] = group
    if observed != expected:
        raise ValueError("Runbook does not match pending host groups")
    counts = {group: len(labels) for group, labels in gap_report["pendingGroupIds"].items()
              if group.startswith("H")}
    return {"planned": len(observed), "groups": counts}


STAGE_HEADER = re.compile(r"## Etap ([1-9][0-9]*) — .+")
STAGE_PROVENANCE = re.compile(
    r"Kod: ([a-f0-9]{40}); \[CI ([1-9][0-9]*)\]"
    r"\(https://github\.com/bartoszruta26-droid/github-autopilot/actions/runs/([1-9][0-9]*)\); "
    r"job ([1-9][0-9]*); próba ([1-9][0-9]*); ([1-9][0-9]*) powiązań; "
    r"([1-9][0-9]*) testów, (0|[1-9][0-9]*) pominiętych\.")


def audit_stage_sources(document):
    """Check declared source/run/job/attempt bindings and counts, not remote authenticity."""
    if not isinstance(document, str):
        raise ValueError("Expected implementation document")
    stages, seen, runs, jobs = [], set(), {}, {}
    stage = None

    def close_stage():
        if stage is None:
            return
        if stage["source"] is None or stage["observed"] != stage["count"]:
            raise ValueError("Missing or inconsistent stage provenance")
        stages.append(stage.copy())

    for line in document.splitlines():
        if line.startswith("## Etap "):
            close_stage()
            match = STAGE_HEADER.fullmatch(line)
            if not match or int(match.group(1)) != len(stages) + 1:
                raise ValueError("Invalid stage sequence")
            stage = {"source": None, "count": None, "observed": 0}
        elif line.startswith("Kod:"):
            match = STAGE_PROVENANCE.fullmatch(line)
            if stage is None or stage["source"] is not None or not match:
                raise ValueError("Missing or duplicate stage source")
            sha, run, link, job, attempt, count, total, skipped = match.groups()
            run, link, job, attempt, count, total, skipped = map(
                int, (run, link, job, attempt, count, total, skipped))
            if run != link or skipped >= total:
                raise ValueError("Invalid stage CI reference or test count")
            identity = (sha, job, attempt, total, skipped)
            if (run in runs and runs[run] != identity
                    or job in jobs and jobs[job] != run):
                raise ValueError("Conflicting historical run or job identity")
            runs[run], jobs[job] = identity, run
            stage.update(source=sha, count=count, run=run, job=job, attempt=attempt)
        elif ROW_START.match(line):
            match = IMPLEMENTATION_ROW.fullmatch(line)
            if stage is None or stage["source"] is None or not match:
                raise ValueError("Unbound or malformed implementation row")
            label, module, method, sha, linked_module, limitation = match.groups()
            _identifier(label, IMPLEMENTATION_TOTAL, seen)
            if sha != stage["source"] or module != linked_module or not limitation.strip():
                raise ValueError("Implementation row does not match stage source")
            stage["observed"] += 1
    close_stage()
    if not stages:
        raise ValueError("Missing evidence stages")
    return {"stages": len(stages), "mapped": len(seen), "distinctRuns": len(runs)}


def audit_candidate_host(host, *, candidate_version, candidate_sha):
    """Audit a separate candidate matrix without transferring historical PASS.

    The report checks only record structure and identity. Neither a record
    nor an all-PASS matrix independently verifies external host execution.
    Numeric staged versions match the package builder's release policy.
    """
    if (not isinstance(candidate_version, str) or not re.fullmatch(
            r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-[1-9][0-9]*)?",
            candidate_version)):
        raise ValueError("Expected exact candidate package version")
    if not isinstance(candidate_sha, str) or not re.fullmatch(r"[a-f0-9]{40}", candidate_sha):
        raise ValueError("Expected immutable candidate SHA")
    identity_pattern = re.compile(
        rf"{re.escape(candidate_version)} / {candidate_sha} / "
        r"(CHAT_ANDROID|CHAT_IOS|CHAT_WEB|CHAT_DESKTOP|WORK|UNKNOWN) / "
        r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)")
    seen, groups = set(), {state: [] for state in ("PASS", "FAIL", "BLOCKED", "NOT_RUN")}
    for label, criterion, state, identity, evidence in _rows(host, HOST_ROW):
        _identifier(label, HOST_TOTAL, seen)
        if not criterion.strip() or state not in groups:
            raise ValueError("Invalid host criterion or status")
        identity, evidence = identity.strip(), evidence.strip()
        if state == "NOT_RUN":
            if (identity, evidence) != ("—", "—"):
                raise ValueError("NOT_RUN cannot carry a completion claim")
        else:
            match = identity_pattern.fullmatch(identity)
            if (not match or evidence.casefold() in EVIDENCE_PLACEHOLDERS
                    or any(ord(ch) < 32 or ord(ch) == 127 for ch in evidence)):
                raise ValueError("Host record must match exact candidate and evidence")
            environment, observed_at = match.groups()
            if environment == "UNKNOWN" and state != "BLOCKED":
                raise ValueError("Unknown environment cannot prove host execution")
            datetime.strptime(observed_at, "%Y-%m-%dT%H:%M:%SZ")
        groups[state].append(label)
    if seen != set(range(1, HOST_TOTAL + 1)):
        raise ValueError("Incomplete host criterion inventory")
    for labels in groups.values():
        labels.sort(key=lambda label: int(label[1:]))
    return {"candidateVersion": candidate_version, "candidateSha": candidate_sha,
            "counts": {state: len(labels) for state, labels in groups.items()},
            "pendingIds": groups["NOT_RUN"], "failedIds": groups["FAIL"],
            "blockedIds": groups["BLOCKED"],
            "allRecordedPass": len(groups["PASS"]) == HOST_TOTAL,
            "externallyVerified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--implementation", type=Path,
                        default=ROOT / "docs/verification/LEGACY_IMPLEMENTATION_EVIDENCE.md")
    parser.add_argument("--host", type=Path, default=ROOT / "docs/verification/HOST_EVALUATION.md")
    parser.add_argument("--gaps", type=Path, default=ROOT / "docs/verification/LEGACY_GAPS.md")
    parser.add_argument("--runbook", type=Path, default=ROOT / "docs/verification/HOST_RUNBOOK_0395.md")
    parser.add_argument("--candidate-host", type=Path)
    parser.add_argument("--candidate-version")
    parser.add_argument("--candidate-sha")
    args = parser.parse_args()
    candidate_fields = (args.candidate_host, args.candidate_version, args.candidate_sha)
    if any(value is not None for value in candidate_fields) and not all(
            value is not None for value in candidate_fields):
        parser.error("--candidate-host, --candidate-version and --candidate-sha are required together")
    report = audit_ledgers(args.implementation.read_text(encoding="utf-8"),
                           args.host.read_text(encoding="utf-8"))
    report["stageSources"] = audit_stage_sources(args.implementation.read_text(encoding="utf-8"))
    report["gapPlan"] = audit_gap_plan(args.gaps.read_text(encoding="utf-8"),
                                      report["implementation"])
    report["hostRunbook"] = audit_host_runbook(args.runbook.read_text(encoding="utf-8"),
                                               args.gaps.read_text(encoding="utf-8"),
                                               report["implementation"])
    if args.candidate_host is not None:
        report["candidateHost"] = audit_candidate_host(
            args.candidate_host.read_text(encoding="utf-8"),
            candidate_version=args.candidate_version, candidate_sha=args.candidate_sha)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
