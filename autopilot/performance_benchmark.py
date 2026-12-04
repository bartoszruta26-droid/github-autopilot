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


def benchmark_read_planning(*, source_sha, work_count, unique_count, repeats=7,
                            max_batch=20, authorized):
    """Compare equivalent pure local planning outputs, not GitHub latency."""
    if authorized is not True:
        raise PermissionError("Benchmark not authorized")
    if type(repeats) is not int or not 3<=repeats<=100:
        raise ValueError("Invalid repeat count")
    rows,workload=fixture(work_count,unique_count=unique_count)
    workload=hashlib.sha256((workload+":"+str(max_batch)).encode()).hexdigest()
    expected=reference_keys(rows)
    def candidate():
        plan=plan_reads(rows,authorized=True,scope_id="synthetic",max_batch=max_batch)
        return [key for batch in plan["batches"] for key in batch]
    methods={"reference":lambda:reference_keys(rows),"candidate":candidate}
    env=platform.system()+"-"+platform.machine()+"-Python-"+platform.python_version()
    nonce=uuid.uuid4().hex
    samples={k:[] for k in methods}
    for i in range(repeats):
        order=tuple(methods) if i%2==0 else tuple(reversed(methods))
        for name in order:
            label=f"{nonce}-{name}-{i}"
            s=record_local_sample(methods[name],run=label,receipt=label,source_sha=source_sha,
                                  workload=workload,environment=env,expected=expected,authorized=True)
            samples[name].append(s)
    summary={k:summarize_samples(v,authorized=True) for k,v in samples.items()}
    equivalent=all(s["metrics"]["verifiedUnits"]==1 for rows in samples.values() for s in rows)
    return {"observation":"SYNTHETIC","sourceSha":source_sha,"workload":workload,
            "requested":work_count,"unique":unique_count,"repeats":repeats,
            "equivalent":equivalent,"samples":samples,"summary":summary,
            "hostSpeedup":None,"providerCallSavings":None}


def main(argv=None):
    """Print a machine-readable local report; no service or external action."""
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha",required=True)
    parser.add_argument("--repeats",type=int,default=7)
    args=parser.parse_args(argv)
    reports=[benchmark_read_planning(source_sha=args.source_sha,work_count=n,
                                    unique_count=min(n,3),repeats=args.repeats,authorized=True)
             for n in (3,9,27)]
    print(json.dumps({"schemaVersion":1,"observation":"SYNTHETIC",
                      "sourceSha":args.source_sha,"reports":reports},
                     sort_keys=True,allow_nan=False))
    return 0 if all(r["equivalent"] for r in reports) else 1


if __name__=="__main__":
    raise SystemExit(main())
