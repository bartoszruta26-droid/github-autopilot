"""Paired benchmark summaries over caller-observed facts, not host measurements."""
import math
import re
from statistics import median

COUNTS = ("reads", "writes", "verifiedUnits", "interventions", "regressions")
METRICS = ("seconds",) + COUNTS
IDENTITY = ("host", "protocol", "scope", "branch", "sessionId", "evidenceRef")
REQUIRED = {"pair", "group", "head", "model", "pluginVersion", "termination", *METRICS}
OPTIONAL = {*IDENTITY, "observation"}
TERMINATIONS = {"COMPLETE", "BATCH_END", "BLOCKED", "HOST_LIMIT", "USER_STOP", "UNKNOWN"}

# Build invariant sets once, not for each synthetic benchmark record.
_ALLOWED_FIELDS = REQUIRED | OPTIONAL
_TERMINATION_OPTIONS = frozenset(TERMINATIONS)


def _label(value):
    return (isinstance(value, str) and bool(value.strip()) and
            not any(ord(c) < 32 or ord(c) == 127 for c in value))


def _finite(value):
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _validate(row):
    if not isinstance(row, dict) or not REQUIRED <= set(row) <= _ALLOWED_FIELDS:
        raise ValueError("Invalid benchmark fields")
    if not all(_label(row[k]) for k in ("pair", "model")):
        raise ValueError("Invalid benchmark identity")
    if not isinstance(row["head"], str) or not re.fullmatch(r"[a-f0-9]{40}", row["head"]):
        raise ValueError("Invalid source SHA")
    if row["group"] not in ("A", "B") or row["termination"] not in _TERMINATION_OPTIONS:
        raise ValueError("Invalid group or termination")
    version = row["pluginVersion"]
    if ((row["group"] == "A" and version is not None) or
            (row["group"] == "B" and not _label(version))):
        raise ValueError("Invalid A/B plugin version")
    for key in METRICS:
        v = row[key]
        if v is None:
            continue
        if key == "seconds":
            if type(v) not in (int, float) or v < 0 or not _finite(v):
                raise ValueError("Invalid duration")
        elif type(v) is not int or v < 0:
            raise ValueError("Invalid count")
    if any(k in row and not _label(row[k]) for k in IDENTITY):
        raise ValueError("Invalid comparison metadata")
    if "observation" in row and row["observation"] not in ("HOST", "SYNTHETIC"):
        raise ValueError("Invalid observation type")


def analyze_benchmark(records):
    """Report paired medians; no network, timing, or independent host attestation.

    Legacy records are accepted but not comparable without explicit metadata.
    HOST is an assertion by the executor; external evidence must be verified
    independently. A ready evidence set does not establish a causal effect.
    """
    if not isinstance(records, (list, tuple)):
        raise ValueError("Expected benchmark records")
    groups, sessions, receipts = {}, set(), set()
    for row in records:
        _validate(row)
        key = row.get("sessionId")
        if key is not None:
            if key in sessions:
                raise ValueError("Duplicate session")
            sessions.add(key)
        receipt = row.get("evidenceRef")
        if receipt is not None:
            if receipt in receipts:
                raise ValueError("Duplicate benchmark evidence")
            receipts.add(receipt)
        group = groups.setdefault(row["pair"], {})
        if row["group"] in group:
            raise ValueError("Duplicate pair group")
        group[row["group"]] = row

    matched, excluded = [], []
    for key, group in sorted(groups.items()):
        reason = None
        if set(group) != {"A", "B"}:
            reason = "INCOMPLETE_PAIR"
        else:
            a, b = group["A"], group["B"]
            if any(k not in row for row in (a, b) for k in OPTIONAL):
                reason = "COMPARABILITY_UNCONFIRMED"
            elif any(a[k] != b[k] for k in ("head", "model", "host", "protocol", "scope", "observation")):
                reason = "CONTEXT_MISMATCH"
            elif a["branch"] == b["branch"] or a["evidenceRef"] == b["evidenceRef"]:
                reason = "NOT_INDEPENDENT"
            elif a["termination"] != b["termination"]:
                reason = "TERMINATION_MISMATCH"
            elif any(row["termination"] in ("UNKNOWN", "USER_STOP") for row in (a, b)):
                reason = "TERMINATION_UNCOMPARABLE"
        if reason:
            excluded.append({"pair": key, "reason": reason})
        else:
            matched.append((a, b))

    def rate(row):
        n, d = row["interventions"], row["verifiedUnits"]
        return n / d if n is not None and d not in (None, 0) else None

    def summary(getter):
        try:
            values = [(getter(a), getter(b)) for a, b in matched]
            if any(v is not None and not _finite(v) for pair in values for v in pair):
                raise ValueError("Nonfinite benchmark statistic")
            return summarize_values(values)
        except OverflowError as exc:
            raise ValueError("Unrepresentable benchmark statistic") from exc

    def summarize_values(values):
        values = [(a, b) for a, b in values if a is not None and b is not None]
        ordered_a = sorted(a for a, b in values)
        ordered_b = sorted(b for a, b in values)
        def p95(ordered):
            return ordered[math.ceil(0.95*len(ordered))-1] if ordered else None
        def middle(ordered):
            n = len(ordered)
            if not n:
                return None
            i = n // 2
            return ordered[i] if n % 2 else (ordered[i-1] + ordered[i]) / 2
        result = {"pairs": len(values),
                "p95A": p95(ordered_a),
                "p95B": p95(ordered_b),
                "medianA": middle(ordered_a),
                "medianB": middle(ordered_b),
                "medianDelta": median(b-a for a, b in values) if values else None}
        if any(v is not None and not _finite(v) for v in result.values()):
            raise ValueError("Nonfinite benchmark statistic")
        return result

    metrics = {k: summary(lambda row, key=k: row[key]) for k in METRICS}
    metrics["interventionsPerUnit"] = summary(rate)
    def throughput(row):
        n, seconds = row["verifiedUnits"], row["seconds"]
        return n*3600/seconds if n is not None and seconds not in (None, 0) else None
    metrics["verifiedUnitsPerHour"] = summary(throughput)
    homogeneous = len({(b["pluginVersion"], b["host"], b["model"], b["head"],
                        b["scope"], b["protocol"]) for a, b in matched}) == 1
    # Complete matched observations are a minimum evidence gate, not a result
    # of independent inspection and not a statistical significance claim.
    ready = (len(matched) >= 3 and not excluded and homogeneous
             and all(a["observation"] == b["observation"] == "HOST"
                     and a["termination"] in ("COMPLETE", "BATCH_END")
                     and a["seconds"] not in (None, 0) and b["seconds"] not in (None, 0)
                     for a, b in matched)
             and all(metrics[k]["pairs"] == len(matched) for k in METRICS))
    return {"matchedPairs": len(matched), "excluded": excluded,
            "hostEvidenceReady": ready, "metrics": metrics}
