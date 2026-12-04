"""Compare full APNC1 FFI compiler profiles on identical held-out fixtures."""
import argparse
import json
import math
import platform
import time
from pathlib import Path
from autopilot.native_compare import WORKLOADS, summarize
from autopilot.native_ffi import NativeIdentity, reference_checked
from autopilot.native_ffi_compare import differential, boundary
from autopilot.native_identity import MAGIC, canonicalize_frame
from autopilot.native_identity_check import record
from autopilot.native_profile_policy import review_profile

PROFILES=("O2","O3","O3-lto","O3-pgo")
TRAIN_ROWS=(19,37,79,181,509,997,3071)

def train(lib):
    count=0
    for n in TRAIN_ROWS:
        for i in range(12):
            frame=MAGIC+b"".join(record(j%13,repo=b"Train/Corpus",path=f"training/{j%13:03}-".encode()+b"q"*(23+i)) for j in range(n))
            for reuse in (True,False):
                reference_checked(lib,frame,reuse=reuse)
                count+=1
                try:
                    reference_checked(lib,frame+record(0,path=b"bad\\path"),reuse=reuse)
                except ValueError:
                    count+=1
                else:
                    raise RuntimeError("Training rejection mismatch")
    return count

def measure(libs, n, unique, width, repeats, costs):
    frame=MAGIC+b"".join(record(i%unique,path=f"src/{i%unique:05}-".encode()+b"x"*width) for i in range(n))
    expected=canonicalize_frame(frame)
    loops=max(2,min(200,1000//n))
    samples={name:[] for name in libs}
    names=list(libs)
    for rep in range(repeats):
        for name in names[rep%len(names):]+names[:rep%len(names)]:
            start=time.perf_counter_ns()
            for _ in range(loops):
                if libs[name].canonicalize(frame)!=expected:
                    raise RuntimeError("Timed full-pipeline mismatch")
            ns=time.perf_counter_ns()-start
            if ns<=0: raise RuntimeError("Invalid clock")
            samples[name].append(ns/loops)
    return {"requests":n,"unique":unique,"pathPayloadBytes":width,"inputBytes":len(frame),
            "iterationsPerSample":loops,"equivalent":True,
            "timings":{name:summarize(values) for name,values in samples.items()},
            "review":{name:review_profile(samples["O3"],values,
                extra_build_seconds=max(0,costs[name]-costs["O3"]))
                for name,values in samples.items() if name!="O3"}}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train",type=Path)
    parser.add_argument("--train-sha256")
    parser.add_argument("--library",action="append",nargs=3,metavar=("PROFILE","PATH","SHA256"))
    parser.add_argument("--build-costs",type=Path)
    parser.add_argument("--source-sha")
    parser.add_argument("--repeats",type=int,default=11)
    args=parser.parse_args()
    if args.train:
        if not args.train_sha256 or args.library:
            raise ValueError("Isolated training requires digest and no measured libraries")
        lib=NativeIdentity(args.train,expected_sha256=args.train_sha256)
        print(json.dumps({"trainingRows":TRAIN_ROWS,"trainingCalls":train(lib),"measurementSeparate":True}))
        return
    if not args.source_sha or len(args.source_sha)!=40 or any(c not in "0123456789abcdef" for c in args.source_sha):
        raise ValueError("Exact source SHA required")
    if not 11<=args.repeats<=31 or not args.build_costs:
        raise ValueError("Comparable samples and build costs required")
    entries=args.library or []
    if len(entries)!=len(PROFILES) or {e[0] for e in entries}!=set(PROFILES):
        raise ValueError("All four compiler profiles required")
    costs=json.loads(args.build_costs.read_text())
    if set(costs)!=set(PROFILES) or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in costs.values()):
        raise ValueError("Invalid build costs")
    libs={name:NativeIdentity(path,expected_sha256=digest) for name,path,digest in entries}
    cases=differential({f"{name}:{reuse}":lambda x,lib=lib,reuse=reuse:reference_checked(lib,x,reuse=reuse)
                        for name,lib in libs.items() for reuse in (True,False)})
    checks={name:boundary(lib) for name,lib in libs.items()}
    report={"schema":"APNC1-FFI-COMPILER-1","observation":"SYNTHETIC","sourceSha":args.source_sha,
            "environment":platform.platform(),"librarySha256":{n:d for n,_,d in entries},
            "totalBuildSeconds":costs,"referenceParityCasesPerMode":cases,"boundaryChecks":checks,
            "reports":[measure(libs,*w,args.repeats,costs) for w in WORKLOADS],
            "hostSpeedup":None,"productionEnabled":False}
    print(json.dumps(report,sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
