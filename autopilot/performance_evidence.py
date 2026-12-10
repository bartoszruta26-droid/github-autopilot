"""Measured performance evidence helpers. No host instrumentation or authority."""
import math
import re

PHASES = ("model", "transport", "local", "ci", "other")
METRICS = ("calls", "bytes", "verifiedUnits", "regressions")
SHA = re.compile(r"[a-f0-9]{40}")
DIGEST = re.compile(r"[a-f0-9]{64}")


def _count(v):
    if type(v) is not int or not 0 <= v < 2**63:
        raise ValueError("Expected nonnegative integer")
    return v


def _label(v):
    if not isinstance(v, str) or not v.strip() or len(v)>256 or not v.isprintable():
        raise ValueError("Invalid evidence label")
    return v


def validate_sample(sample):
    """Validate exclusive measured phases; missing observations stay unknown."""
    fields = {"run", "receipt", "sourceSha", "workload", "environment",
              "observation", "wallNs", "phaseNs", "metrics"}
    if not isinstance(sample, dict) or set(sample) != fields:
        raise ValueError("Invalid sample shape")
    for k in ("run", "receipt", "environment"):
        _label(sample[k])
    for key, pattern in (("sourceSha",SHA), ("workload",DIGEST)):
        if not isinstance(sample[key],str) or not pattern.fullmatch(sample[key]):
            raise ValueError("Invalid pinned sample identity")
    if sample["observation"] not in ("HOST","SYNTHETIC"):
        raise ValueError("Unknown observation class")
    wall = sample["wallNs"]
    if wall is not None:
        _count(wall)
        if wall == 0:
            raise ValueError("Measured wall duration must be positive")
    for field, names in (("phaseNs", PHASES), ("metrics", METRICS)):
        values = sample[field]
        if not isinstance(values,dict) or set(values) != set(names):
            raise ValueError("Explicit observation availability required")
        for v in values.values():
            if v is not None:
                _count(v)
    known = sum(v for v in sample["phaseNs"].values() if v is not None)
    if wall is not None and known > wall:
        raise ValueError("Exclusive phase observations overlap or exceed wall")
    return True


def _series(values):
    known = [v for v in values if v is not None]
    n = len(known)
    result = {"observed":n,"total":len(values),"median":None,"p95":None}
    if n and n == len(values):
        ordered = sorted(known)
        middle = n // 2
        result["median"] = ordered[middle] if n % 2 else (ordered[middle-1]+ordered[middle])/2
        result["p95"] = ordered[math.ceil(.95*n)-1]
    return result


def summarize_samples(samples, *, authorized):
    """Summarize one pinned cohort, excluding mixed host/synthetic evidence."""
    if authorized is not True:
        raise PermissionError("Performance evidence access not authorized")
    if not isinstance(samples,(tuple,list)) or not samples:
        raise ValueError("Explicit nonempty sample cohort required")
    identities, receipts = set(), set()
    cohort = None
    for s in samples:
        validate_sample(s)
        key = tuple(s[k] for k in ("sourceSha","workload","environment","observation"))
        if cohort is not None and key != cohort:
            raise ValueError("Incomparable cohort")
        cohort = key
        if s["run"] in identities or s["receipt"] in receipts:
            raise ValueError("Duplicate run or receipt")
        identities.add(s["run"]); receipts.add(s["receipt"])
    return {"sourceSha":cohort[0],"workload":cohort[1],"environment":cohort[2],
            "observation":cohort[3],"samples":len(samples),
            "wallNs":_series([s["wallNs"] for s in samples]),
            "phaseNs":{k:_series([s["phaseNs"][k] for s in samples]) for k in PHASES},
            "metrics":{k:_series([s["metrics"][k] for s in samples]) for k in METRICS}}


def amdahl(local_fraction, local_speedup):
    """Hypothetical bound only, not a measured AutoPilot speedup."""
    if (type(local_fraction) not in (int,float) or not 0 <= local_fraction <= 1
            or type(local_speedup) not in (int,float) or local_speedup < 1):
        raise ValueError("Invalid Amdahl inputs")
    try:
        finite = math.isfinite(local_speedup)
    except OverflowError as exc:
        raise ValueError("Invalid Amdahl inputs") from exc
    if not finite:
        raise ValueError("Invalid Amdahl inputs")
    if local_fraction == 1:
        return float(local_speedup)
    return 1/(1-local_fraction+local_fraction/local_speedup)


def compare_cohorts(before, after, *, authorized, minimum_samples=3,
                    min_speedup=1.0, required_gates, max_p95_ratio=1.0):
    """Advisory comparison; caller must independently verify gate receipts."""
    if type(minimum_samples) is not int or minimum_samples < 2:
        raise ValueError("Minimum sample count must be at least two")
    for value, message in ((min_speedup, "Invalid target speedup"),
                           (max_p95_ratio, "Invalid tail latency tolerance")):
        if type(value) not in (int,float) or value < 1:
            raise ValueError(message)
        try:
            finite = math.isfinite(value)
        except OverflowError as exc:
            raise ValueError(message) from exc
        if not finite:
            raise ValueError(message)
    if not isinstance(required_gates,dict) or set(required_gates)!={"authorization","verification","fullCI"}:
        raise ValueError("Explicit required gates")
    if any(type(x) is not bool for x in required_gates.values()):
        raise ValueError("Explicit gate observations")
    a,b = (summarize_samples(x,authorized=authorized) for x in (before,after))
    if any(a[k]!=b[k] for k in ("workload","environment","observation")):
        raise ValueError("Incomparable benchmark")
    if ({s["receipt"] for s in before} & {s["receipt"] for s in after}
            or {s["run"] for s in before} & {s["run"] for s in after}):
        raise ValueError("Replayed comparison evidence")
    if not all(required_gates.values()):
        return {"decision":"BLOCKED","reason":"REQUIRED_GATE","speedup":None}
    if min(a["samples"],b["samples"]) < minimum_samples:
        return {"decision":"PARTIAL","reason":"SAMPLE_SIZE","speedup":None}
    for rows in (before,after):
        if any(s["wallNs"] is None or any(s["metrics"][k] is None
                 for k in ("verifiedUnits","regressions")) for s in rows):
            return {"decision":"PARTIAL","reason":"MEASUREMENT_MISSING","speedup":None}
    counts = {s["metrics"]["verifiedUnits"] for s in (*before,*after)}
    if len(counts)!=1 or 0 in counts:
        return {"decision":"BLOCKED","reason":"WORK_NOT_EQUIVALENT","speedup":None}
    if any(s["metrics"]["regressions"] for s in (*before,*after)):
        return {"decision":"BLOCKED","reason":"REGRESSION","speedup":None}
    # Compare measured integer nanoseconds against the exact represented ratio.
    numerator, denominator = max_p95_ratio.as_integer_ratio()
    if b["wallNs"]["p95"]*denominator > a["wallNs"]["p95"]*numerator:
        return {"decision":"BLOCKED","reason":"TAIL_LATENCY_REGRESSION","speedup":None}
    gain = a["wallNs"]["median"]/b["wallNs"]["median"]
    return {"decision":"PASS" if gain>=min_speedup else "NO_GAIN","reason":"MEASURED_COHORT",
            "speedup":gain,"observation":a["observation"]}


def record_local_sample(work, *, run, receipt, source_sha, workload, environment,
                        expected, authorized, clock=None):
    """Time one explicitly supplied local callable; never labels it HOST.

    The expected result is a trusted caller fixture; this is not CI proof or
    an external mutation receipt. Exceptions propagate and are not successes.
    """
    import time
    if authorized is not True:
        raise PermissionError("Local benchmark not authorized")
    if not callable(work) or (clock is not None and not callable(clock)):
        raise ValueError("Invalid local benchmark callable")
    timer = time.perf_counter_ns if clock is None else clock
    shell = {"run":run,"receipt":receipt,"sourceSha":source_sha,"workload":workload,
             "environment":environment,"observation":"SYNTHETIC","wallNs":None,
             "phaseNs":dict.fromkeys(PHASES,None),"metrics":dict.fromkeys(METRICS,None)}
    validate_sample(shell)
    start = _count(timer())
    value = work()
    end = _count(timer())
    if end <= start:
        raise ValueError("Local timer did not advance")
    shell["wallNs"]=end-start
    shell["phaseNs"]["local"]=end-start
    equivalent = value == expected
    if type(equivalent) is not bool:
        raise ValueError("Benchmark equivalence must be an explicit boolean")
    shell["metrics"]["verifiedUnits"]=int(equivalent)
    shell["metrics"]["regressions"]=int(not equivalent)
    validate_sample(shell)
    return shell
