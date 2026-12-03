"""Structural audit of historical test links and separate host records.

This developer tool does not fetch GitHub, verify remote CI, or prove host runs.
"""
import argparse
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
        elif (not re.search(r"(?<![0-9])\d+\.\d+\.\d+(?![0-9])", identity)
              or not re.search(r"(?<![a-f0-9])[a-f0-9]{40}(?![a-f0-9])", identity)
              or not evidence or evidence == "—"):
            raise ValueError("Reported host status requires SHA and evidence")
    if host_ids != set(range(1, HOST_TOTAL + 1)):
        raise ValueError("Incomplete host criterion inventory")
    return {"implementation": {"mapped": len(mapped), "unmapped": IMPLEMENTATION_TOTAL - len(mapped),
            "distinctMethods": len(methods), "sourceCommits": sorted(sources),
            "unmappedIds": [f"E{i:02d}" for i in range(1, IMPLEMENTATION_TOTAL + 1) if i not in mapped]},
            "host": {"total": HOST_TOTAL, "notRun": not_run, "reported": HOST_TOTAL - not_run}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--implementation", type=Path,
                        default=ROOT / "docs/verification/LEGACY_IMPLEMENTATION_EVIDENCE.md")
    parser.add_argument("--host", type=Path, default=ROOT / "docs/verification/HOST_EVALUATION.md")
    args = parser.parse_args()
    print(json.dumps(audit_ledgers(args.implementation.read_text(encoding="utf-8"),
                                  args.host.read_text(encoding="utf-8")), indent=2))


if __name__ == "__main__":
    main()
