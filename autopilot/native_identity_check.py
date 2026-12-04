"""Isolated APNC1 CI experiment. Execute only an explicitly trusted built binary."""
import argparse
import hashlib
import json
import random
import statistics
import subprocess
import time
from pathlib import Path
from autopilot.native_identity import (canonicalize_frame, canonicalize_frame_memoized,
                                       MAGIC, MAX_INPUT, MAX_ROWS)


def record(i, *, repo=b"Owner/Repo", sha=b"a"*40, path=None):
    if path is None:
        path=f"src/item-{i:05}.py".encode()
    return b"\t".join((repo,sha,path))+b"\n"


def invoke(binary, frame):
    # This is a trusted CI fixture binary, not a production sandbox.
    return subprocess.run([str(binary)],input=frame,capture_output=True,
                          timeout=5,check=False)


def differential(binary):
    rng=random.Random(108)
    frames=[MAGIC, MAGIC+record(0,path="Łódź/źródło.py".encode()),
            MAGIC+record(0)*MAX_ROWS, MAGIC+record(0)*(MAX_ROWS+1),
            MAGIC+b"x"*MAX_INPUT, b"APNC2\n", MAGIC+b"\n",
            MAGIC+record(0)[:-1], MAGIC+record(0,path=b"bad\xff"),
            MAGIC+record(0,repo=b"../repo"), MAGIC+record(0,sha=b"A"*40),
            MAGIC+record(0,path=b"a/../b"), MAGIC+record(0,path=b"a\0"),
            MAGIC+record(0,path=b"a\tb"), MAGIC+record(0,path=b"a\rb")]
    for _ in range(100):
        n=rng.randrange(1,81)
        items=[record(rng.randrange(1,17),repo=rng.choice((b"Owner/Repo",b"owner/repo",b"other/repo")))
               for _ in range(n)]
        frames.append(MAGIC+b"".join(items))
    for frame in frames:
        try:
            expected=canonicalize_frame(frame)
        except ValueError:
            expected=None
        try:
            memoized=canonicalize_frame_memoized(frame)
        except ValueError:
            memoized=None
        if memoized!=expected:
            raise RuntimeError("Memoized Python oracle mismatch")
        got=invoke(binary,frame)
        if expected is None:
            if got.returncode!=2 or got.stdout:
                raise RuntimeError("APNC1 rejection mismatch")
        elif got.returncode!=0 or got.stdout!=expected:
            raise RuntimeError("APNC1 output mismatch")
    return len(frames)


def benchmark(binary, n, unique, repeats):
    frame=MAGIC+b"".join(record(i%unique) for i in range(n))
    expected=canonicalize_frame(frame)
    samples={"python":[],"pythonMemoized":[],"rustProcess":[]}
    def python():
        return canonicalize_frame(frame)
    def rust():
        result=invoke(binary,frame)
        if result.returncode!=0:
            raise RuntimeError("Native fixture failed")
        return result.stdout
    functions={"python":python,"pythonMemoized":lambda:canonicalize_frame_memoized(frame),
               "rustProcess":rust}
    for i in range(repeats):
        names=tuple(samples)
        offset=i%len(names)
        order=names[offset:]+names[:offset]
        for name in order:
            start=time.perf_counter_ns()
            value=functions[name]()
            elapsed=time.perf_counter_ns()-start
            if value!=expected or elapsed<=0:
                raise RuntimeError("Invalid benchmark observation")
            samples[name].append(elapsed)
    def summary(v):
        return {"samples":len(v),"medianNs":statistics.median(v),
                "p95Ns":sorted(v)[(95*len(v)+99)//100-1],"rawNs":v}
    timings={k:summary(v) for k,v in samples.items()}
    return {"requests":n,"unique":unique,"inputBytes":len(frame),"outputBytes":len(expected),
            "timings":timings,"equivalent":True,
            "rustVsMemoizedMedianRatio":timings["pythonMemoized"]["medianNs"]/timings["rustProcess"]["medianNs"]}


# Frozen in source before this candidate's measurements. Local review only.
EXPERIMENT_POLICY={"minimumSamples":7,"minimumMedianRatio":1.2,"maxP95Ratio":1.0,
                   "minimumDifferentialCases":115}

def local_review(report, differential_cases):
    """Recommend repeat experiments, never production activation.

    Missing, malformed or nonfinite evidence is PARTIAL, not a performance win.
    """
    policy=EXPERIMENT_POLICY
    if (type(differential_cases) is not int
            or differential_cases<policy["minimumDifferentialCases"]
            or not isinstance(report,dict) or report.get("equivalent") is not True):
        return "PARTIAL"
    timings=report.get("timings")
    if not isinstance(timings,dict):
        return "PARTIAL"
    def valid(item):
        if not isinstance(item,dict) or type(item.get("samples")) is not int:
            return False
        if item["samples"]<policy["minimumSamples"]:
            return False
        for key in ("medianNs","p95Ns"):
            value=item.get(key)
            if type(value) not in (int,float) or not 0<value<=2**64-1:
                return False
        return item["p95Ns"]>=item["medianNs"]
    a,b=timings.get("pythonMemoized"),timings.get("rustProcess")
    if not valid(a) or not valid(b):
        return "PARTIAL"
    if (a["medianNs"]/b["medianNs"]<policy["minimumMedianRatio"]
            or b["p95Ns"]/a["p95Ns"]>policy["maxP95Ratio"]):
        return "KEEP_PYTHON"
    return "REPEAT_LOCAL_EXPERIMENT"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary",required=True,type=Path)
    parser.add_argument("--source-sha",required=True)
    parser.add_argument("--repeats",type=int,default=7)
    args=parser.parse_args()
    if len(args.source_sha)!=40 or any(c not in "0123456789abcdef" for c in args.source_sha):
        raise ValueError("Pinned source SHA required")
    if not 3<=args.repeats<=100:
        raise ValueError("Invalid repeat count")
    binary=args.binary.resolve(strict=True)
    if not binary.is_file():
        raise ValueError("Trusted fixture binary required")
    tested=differential(binary)
    reports=[benchmark(binary,n,u,args.repeats) for n,u in
             ((3,3),(9,3),(27,3),(27,27),(270,27),(2700,270))]
    for report in reports:
        report["localReview"]=local_review(report,tested)
    print(json.dumps({"schema":"APNC1","observation":"SYNTHETIC",
        "policy":EXPERIMENT_POLICY,
        "policyDigest":hashlib.sha256(json.dumps(EXPERIMENT_POLICY,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
        "sourceSha":args.source_sha,"binarySha256":hashlib.sha256(binary.read_bytes()).hexdigest(),
        "differentialCases":tested,"reports":reports,"hostSpeedup":None,
        "providerCallSavings":None,"productionEnabled":False},sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
