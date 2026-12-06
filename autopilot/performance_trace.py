"""Measured wall-time partitions, not a model or host instrumentation service."""
import re

PHASES = frozenset({"tool_read", "tool_write", "ci_wait", "local_compute",
                    "model_observed", "other_observed"})
_FIELDS = {"traceId", "sourceSha", "environment", "workload", "observation",
           "wallNs", "spans", "evidenceRef"}
_SPAN = {"phase", "startNs", "endNs", "evidenceRef"}
MAX_NS = 2**63-1


def _label(value):
    return (isinstance(value, str) and 0 < len(value) <= 1024
            and bool(value.strip()) and not any(ord(ch)<32 or ord(ch)==127 for ch in value))


def _ns(value):
    if type(value) is not int or not 0 <= value <= MAX_NS:
        raise ValueError("Invalid observed nanosecond interval")
    return value


def summarize_trace(record):
    """Exclusive observed spans on one wall clock; gaps stay unclassified.

    Concurrent/overlapping spans are deliberately rejected, not added as
    elapsed time. The caller must independently verify each evidence reference.
    """
    if not isinstance(record, dict) or set(record) != _FIELDS:
        raise ValueError("Invalid trace fields")
    if not all(_label(record[k]) for k in ("traceId","environment","workload","evidenceRef")):
        raise ValueError("Missing trace identity")
    sha = record["sourceSha"]
    if not isinstance(sha,str) or not re.fullmatch(r"[a-f0-9]{40}",sha):
        raise ValueError("Full source SHA required")
    if record["observation"] not in ("HOST","SYNTHETIC","LOCAL"):
        raise ValueError("Unknown observation type")
    wall = _ns(record["wallNs"])
    spans = record["spans"]
    if not isinstance(spans,(list,tuple)):
        raise ValueError("Expected observed spans")
    seen, checked = set(), []
    for span in spans:
        if not isinstance(span, dict) or set(span) != _SPAN:
            raise ValueError("Invalid phase span")
        phase = span["phase"]
        if not isinstance(phase, str) or phase not in PHASES:
            raise ValueError("Invalid phase span")
        start,end = _ns(span["startNs"]),_ns(span["endNs"])
        receipt = span["evidenceRef"]
        if not _label(receipt) or receipt in seen or receipt==record["evidenceRef"]:
            raise ValueError("Duplicate or missing span evidence")
        if not start < end <= wall:
            raise ValueError("Span outside measured wall interval")
        seen.add(receipt)
        checked.append((start,end,phase))
    totals = dict.fromkeys(sorted(PHASES),0)
    previous = 0
    for start,end,phase in sorted(checked):
        if start < previous:
            raise ValueError("Overlapping spans are not exclusive wall time")
        totals[phase] += end-start
        previous = end
    covered = sum(totals.values())
    # No phase observation means UNKNOWN, not a measured zero.
    observed = {phase for _,_,phase in checked}
    return {"traceId":record["traceId"],"sourceSha":sha,
            "environment":record["environment"],"workload":record["workload"],
            "observation":record["observation"],"wallNs":wall,
            "phaseNs":{k:v if k in observed else None for k,v in totals.items()},
            "unclassifiedNs":wall-covered,
            "coverage":covered/wall if wall else None}

def amdahl_bounds(record, phase, speedup):
    """Hypothetical gain bounds; unclassified time is never assumed to be CPU."""
    import math
    if type(speedup) not in (int, float) or not isinstance(phase, str) or phase not in PHASES:
        raise ValueError("Invalid hypothetical acceleration")
    try:
        speedup = float(speedup)
    except OverflowError as exc:
        raise ValueError("Invalid hypothetical acceleration") from exc
    if not math.isfinite(speedup) or speedup < 1:
        raise ValueError("Invalid hypothetical acceleration")
    s = summarize_trace(record)
    wall, measured = s["wallNs"], s["phaseNs"][phase]
    if not wall or measured is None:
        return {"status":"UNKNOWN","lower":None,"upper":None}
    def gain(accelerated_ns):
        # Subtract exact counts first so rounding cannot erase measured time.
        unchanged_ns = wall - accelerated_ns
        if unchanged_ns == 0:
            return speedup
        return wall / (unchanged_ns + accelerated_ns / speedup)
    return {"status":"HYPOTHETICAL","lower":gain(measured),
            "upper":gain(measured+s["unclassifiedNs"])}

def compare_traces(baseline, candidate):
    """Compare equal-workload traces; different source builds remain explicit."""
    a,b = summarize_trace(baseline),summarize_trace(candidate)
    if a["traceId"]==b["traceId"]:
        raise ValueError("Duplicate trace identity")
    def receipts(record):
        return {record["evidenceRef"],*(span["evidenceRef"] for span in record["spans"])}
    if receipts(baseline) & receipts(candidate):
        raise ValueError("Trace evidence reused")
    if any(a[k]!=b[k] for k in ("environment","workload","observation")):
        return {"status":"INCOMPARABLE","wallSpeedup":None,"phaseDeltaNs":None}
    return {"status":"DESCRIPTIVE","sourceShaA":a["sourceSha"],"sourceShaB":b["sourceSha"],
            "observation":a["observation"],
            "wallSpeedup":a["wallNs"]/b["wallNs"] if a["wallNs"] and b["wallNs"] else None,
            "phaseDeltaNs":{k:b["phaseNs"][k]-v if v is not None and b["phaseNs"][k] is not None
                            else None for k,v in a["phaseNs"].items()},
            "unclassifiedDeltaNs":b["unclassifiedNs"]-a["unclassifiedNs"]}
