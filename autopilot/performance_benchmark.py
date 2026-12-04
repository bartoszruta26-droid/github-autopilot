"""Synthetic microbenchmarks; never measure or emulate provider quotas."""
import hashlib
import json
import platform
import uuid
from autopilot.performance_evidence import record_local_sample, summarize_samples
from autopilot.performance_reads import plan_reads


def fixture(work_count, *, unique_count):
    """Deterministic immutable request workload with explicit duplicate ratio."""
    if (type(work_count) is not int or type(unique_count) is not int
            or not 1<=unique_count<=work_count<=10000):
        raise ValueError("Invalid fixture size")
    rows=[dict(repository="fixture/repo",commit="a"*40,
               path="src/file-%05d.py" % (i%unique_count)) for i in range(work_count)]
    workload=hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return rows,workload


def reference_keys(rows):
    """Independent stable first-occurrence reference, no network requests."""
    return list(dict.fromkeys((x["repository"].lower(),x["commit"],x["path"]) for x in rows))
