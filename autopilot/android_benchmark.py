"""Paired Android presentation benchmark; never measures the device itself."""
from statistics import median
from autopilot.run_reporting import _label, _sha

METRICS = ("elapsedSeconds", "uiStalls", "uiStallMs", "verifiedUnits",
           "regressions", "interventions", "reads", "writes")
CONTEXT = ("baseHead", "model", "pluginVersion", "deviceClass", "protocol", "scope")
_FIELDS = {"pair", "mode", "host", "observation", "branch", "sessionId",
           "evidenceRef", "termination", *CONTEXT, *METRICS}


def analyze_android(records):
    """Match FULL/MOBILE in identical conditions; never infer causal speedup.

    uiStalls and uiStallMs require a declared reproducible measurement protocol.
    HOST records require independent authentication outside this pure helper.
    """
    if not isinstance(records, (list, tuple)):
        raise ValueError("Expected paired observations")
    pairs, sessions, refs = {}, set(), set()
    for r in records:
        if not isinstance(r, dict) or set(r) != _FIELDS:
            raise ValueError("Invalid Android record fields")
        if r["mode"] not in ("FULL", "MOBILE") or r["host"] != "ANDROID":
            raise ValueError("Explicit Android presentation mode required")
        if r["observation"] not in ("HOST", "SYNTHETIC"):
            raise ValueError("Unknown observation class")
        if not _sha(r["baseHead"]) or not all(_label(r[k]) for k in (
                "pair", "model", "pluginVersion", "deviceClass", "protocol", "scope",
                "branch", "sessionId", "evidenceRef")):
            raise ValueError("Incomplete comparison identity")
        if r["termination"] not in ("COMPLETE", "BATCH_END", "TIME_END", "BLOCKED",
                                    "HOST_LIMIT", "USER_STOP", "UNKNOWN", "TIME_DRAIN"):
            raise ValueError("Unknown termination")
        if any(r[k] is not None and (type(r[k]) is not int or r[k] < 0) for k in METRICS):
            raise ValueError("Invalid measured metric")
        if r["sessionId"] in sessions or r["evidenceRef"] in refs:
            raise ValueError("Duplicate session or evidence")
        sessions.add(r["sessionId"]); refs.add(r["evidenceRef"])
        group = pairs.setdefault(r["pair"], {})
        if r["mode"] in group:
            raise ValueError("Duplicate pair mode")
        group[r["mode"]] = r

    if len({r['observation'] for r in records}) > 1:
        raise ValueError('Do not mix host and synthetic observations')
    matched, excluded = [], {}
    for pair in sorted(pairs):
        group = pairs[pair]
        if set(group) != {"FULL", "MOBILE"}:
            reason = "INCOMPLETE_PAIR"
        else:
            a, b = group["FULL"], group["MOBILE"]
            if any(a[k] != b[k] for k in (*CONTEXT, "observation")):
                reason = "CONTEXT_MISMATCH"
            elif a["branch"] == b["branch"]:
                reason = "NOT_INDEPENDENT"
            elif a["termination"] != b["termination"] or a["termination"] not in (
                    "COMPLETE", "BATCH_END", "TIME_END", "TIME_DRAIN"):
                reason = "TERMINATION_UNCOMPARABLE"
            else:
                matched.append((a,b)); continue
        excluded[reason] = excluded.get(reason, 0) + 1

    def summary(k):
        values = [(a[k],b[k]) for a,b in matched if a[k] is not None and b[k] is not None]
        return dict(pairs=len(values), medianFull=median(a for a,b in values) if values else None,
                    medianMobile=median(b for a,b in values) if values else None,
                    medianDelta=median(b-a for a,b in values) if values else None)
    metrics = {k:summary(k) for k in METRICS}
    homogeneous = len({tuple(a[k] for k in (*CONTEXT,"observation")) for a,b in matched}) == 1
    ready = (len(matched)>=3 and not excluded and homogeneous
             and all(a["observation"] == "HOST" for a,b in matched)
             and all(v["pairs"]==len(matched) for v in metrics.values()))
    return dict(matchedPairs=len(matched), excluded=excluded, metrics=metrics,
                hostEvidenceReady=ready, provenSpeedup=None, androidFixConfirmed=False)
