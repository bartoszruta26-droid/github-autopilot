"""Synthetic microbenchmarks; never measure or emulate provider quotas."""
import hashlib
import json
import platform
import uuid
from autopilot.performance_evidence import record_local_sample, summarize_samples
from autopilot.read_batch import plan_reads, _plan_reads
from autopilot.immutable_cache import git_blob_sha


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
    if type(max_batch) is not int or not 1<=max_batch<=100:
        raise ValueError("Invalid fixture batch size")
    # max_batch is descriptive grouping only, not a remote call count.
    workload=hashlib.sha256((workload+":released-read-planner:"+str(max_batch)).encode()).hexdigest()
    expected=reference_keys(rows)
    # Adapt the alternate branch benchmark to the released planner contract.
    # Fixture construction is outside the measured interval for both methods.
    requests=[dict(requestId=str(i),repository=x["repository"],head=x["commit"],
                   path=x["path"],blobSha=git_blob_sha(b"fixture"),size=7,required=True)
              for i,x in enumerate(rows)]
    def candidate():
        plan=plan_reads(requests,authorized=True,max_reads=unique_count,
                        max_bytes=unique_count*7)
        if not plan["ready"] or plan["deferred"] or plan["cacheHits"]:
            raise ValueError("Incomplete benchmark candidate")
        return [(x["repository"],x["head"],x["path"]) for x in plan["reads"]]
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
            "hostSpeedup":None,"providerCallSavings":None,
            "comparison":"identity-order equivalence; candidate also validates evidence and budgets"}


def benchmark_validation_reuse(*,source_sha,work_count,unique_count,repeats=7,authorized):
    """Measure equivalent complete planner outputs, differing only in local memoization."""
    if authorized is not True:
        raise PermissionError("Benchmark not authorized")
    if type(repeats) is not int or not 3<=repeats<=100:
        raise ValueError("Invalid repeat count")
    rows,workload=fixture(work_count,unique_count=unique_count)
    workload=hashlib.sha256((workload+":validation-reuse-v1").encode()).hexdigest()
    digest=git_blob_sha(b"fixture")
    requests=[dict(requestId=str(i),repository=x["repository"],head=x["commit"],
                   path=x["path"],blobSha=digest,size=7,required=i%2==0)
              for i,x in enumerate(rows)]
    kw=dict(max_reads=unique_count,max_bytes=unique_count*7,authorized=True)
    expected=_plan_reads(requests,**kw,reuse_validation=False)
    env=platform.system()+"-"+platform.machine()+"-Python-"+platform.python_version()
    nonce=uuid.uuid4().hex
    samples={"uncached":[],"memoized":[]}
    for i in range(repeats):
        order=tuple(samples) if i%2==0 else tuple(reversed(samples))
        for name in order:
            label=f"{nonce}-{name}-{i}"
            sample=record_local_sample(
                lambda: _plan_reads(requests,**kw,reuse_validation=name=="memoized"),
                run=label,receipt=label,source_sha=source_sha,workload=workload,
                environment=env,expected=expected,authorized=True)
            samples[name].append(sample)
    summary={k:summarize_samples(v,authorized=True) for k,v in samples.items()}
    equivalent=all(s["metrics"]["verifiedUnits"]==1 for v in samples.values() for s in v)
    return {"observation":"SYNTHETIC","sourceSha":source_sha,"workload":workload,
            "requested":work_count,"unique":unique_count,"repeats":repeats,
            "equivalent":equivalent,"samples":samples,"summary":summary,
            "localMedianRatio":summary["uncached"]["wallNs"]["median"]/summary["memoized"]["wallNs"]["median"] if equivalent else None,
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
    comparisons=[benchmark_validation_reuse(source_sha=args.source_sha,work_count=n,
                    unique_count=u,repeats=args.repeats,authorized=True)
                 for n,u in ((3,3),(9,3),(27,3),(27,27),(270,27))]
    print(json.dumps({"schemaVersion":1,"observation":"SYNTHETIC",
                      "sourceSha":args.source_sha,"reports":reports,
                      "validationComparisons":comparisons},
                     sort_keys=True,allow_nan=False))
    return 0 if all(r["equivalent"] for r in reports+comparisons) else 1


if __name__=="__main__":
    raise SystemExit(main())
