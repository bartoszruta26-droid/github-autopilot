"""Measured performance evidence helpers. No host instrumentation or authority."""
import math
import re
from statistics import median

PHASES = ("model", "transport", "local", "ci", "other")
METRICS = ("calls", "bytes", "verifiedUnits", "regressions")
SHA = re.compile(r"[a-f0-9]{40}")
DIGEST = re.compile(r"[a-f0-9]{64}")


def _count(v):
    if type(v) is not int or v < 0:
        raise ValueError("Expected nonnegative integer")
    return v


def _label(v):
    if not isinstance(v, str) or not v or len(v)>256 or not v.isprintable():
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
    known = sorted(v for v in values if v is not None)
    complete = bool(known) and len(known)==len(values)
    return {"observed":len(known),"total":len(values),
            "median":median(known) if complete else None,
            "p95":known[math.ceil(.95*len(known))-1] if complete else None}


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
