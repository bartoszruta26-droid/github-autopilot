"""Same-runner synthetic APNC1 comparison; no host or production dispatch."""
import argparse
import hashlib
import json
import math
import platform
import random
import statistics
import subprocess
import time
from pathlib import Path
from autopilot.native_identity import canonicalize_frame, canonicalize_frame_memoized, MAGIC, MAX_INPUT, MAX_ROWS
from autopilot.native_identity_check import record

WORKLOADS=((3,3,16),(27,3,16),(27,27,16),(270,27,64),
           (2700,270,64),(2700,2700,64),(270,270,1024),(9000,9000,48))

def invoke(command, frame, loops=None):
    cmd=list(command)
    if loops is not None:
        cmd+=["--kernel",str(loops)]
    return subprocess.run(cmd,input=frame,capture_output=True,timeout=20,check=False)

def fixtures():
    yield MAGIC
    yield b"APNC2\n"
    yield MAGIC+b"\n"
    yield MAGIC+record(0)[:-1]
    yield MAGIC+record(0)*MAX_ROWS
    yield MAGIC+record(0)*(MAX_ROWS+1)
    yield MAGIC+b"x"*MAX_INPUT
    for repo in (b"../repo",b"a/.",b"a/b/c",b"r/\xff",b"Owner/Repo",b"owner/repo"):
        yield MAGIC+record(0,repo=repo)
    for sha in (b"A"*40,b"a"*39,b"g"*40):
        yield MAGIC+record(0,sha=sha)
    for path in (b"",b"/a",b"a/",b"a//b",b"a/../b",b"a/./b",b"a\\b",b"a\0",b"a\tb",b"a\rb",
                 b"\xff",b"\xc0\xaf",b"\xe0\x80\x80",b"\xed\xa0\x80",b"\xf4\x90\x80\x80",
                 b"\xf0\x90",b"\xc2\x80",b"\xef\xbf\xbf","Łódź/źródło😀.py".encode()):
        yield MAGIC+record(0,path=path)
    # Exercise exact limits, full identity (including commit SHA), and atomic
    # rejection after valid/duplicate prefixes, not just single invalid rows.
    prefix=record(0,path=b"same.py")
    second=record(0,repo=b"owner/repo",sha=b"b"*40,path=b"same.py")
    yield MAGIC+prefix+second+prefix
    yield MAGIC+prefix+record(0,repo=b"other/repo",path=b"same.py")+prefix
    yield MAGIC+prefix+record(0,path=b"Same.py")+prefix
    yield MAGIC+prefix*32+record(0,path=b"bad/../tail")
    yield MAGIC+prefix*32+b"unterminated"
    fixed=len(MAGIC)+len(record(0,path=b""))
    exact_path=b"x"*(MAX_INPUT-fixed)
    yield MAGIC+record(0,path=exact_path)
    yield MAGIC+record(0,path=exact_path+b"x")
    # Check forbidden bytes across scalar/vector boundaries, and valid tails.
    for n in (15,16,17,31,32,33,63,64,65):
        yield MAGIC+record(0,path=b"x"*n)
        for pos in (0,n//2,n-1):
            for bad in (0,1,31,92,127):
                yield MAGIC+record(0,path=b"x"*pos+bytes([bad])+b"x"*(n-pos-1))
    rng=random.Random(114)
    for _ in range(120):
        n=rng.randrange(1,81)
        items=[record(rng.randrange(1,17),repo=rng.choice((b"Owner/Repo",b"owner/repo",b"other/repo")))
               for _ in range(n)]
        yield MAGIC+b"".join(items)
    for _ in range(80):
        path=bytes(rng.randrange(256) for _ in range(rng.randrange(1,65)))
        yield MAGIC+record(0,path=path)

def differential(commands):
    count=0
    for frame in fixtures():
        try:
            expected=canonicalize_frame(frame)
        except ValueError:
            expected=None
        try:
            optimized=canonicalize_frame_memoized(frame)
        except ValueError:
            optimized=None
        if optimized!=expected:
            raise RuntimeError("Python differential mismatch")
        for name,cmd in commands.items():
            got=invoke(cmd,frame)
            if expected is None:
                if got.returncode!=2 or got.stdout:
                    raise RuntimeError(f"{name}: rejection mismatch at case {count}")
            elif got.returncode!=0 or got.stdout!=expected:
                raise RuntimeError(f"{name}: output mismatch at case {count}")
        count+=1
    return count

def summarize(samples):
    values=list(samples)
    if not values or any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in values):
        raise ValueError("Positive finite timing observations required")
    return {"samples":len(values),"medianNs":statistics.median(values),
            "p95Ns":sorted(values)[(95*len(values)+99)//100-1],"rawNs":values}

def benchmark_frame(n, unique, width, repeats):
    """Bound allocation before constructing any synthetic workload."""
    if any(type(v) is not int for v in (n,unique,width,repeats)):
        raise ValueError("Integer benchmark parameters required")
    if not (1<=unique<=n<=MAX_ROWS and 0<=width<=MAX_INPUT and 1<=repeats<=100):
        raise ValueError("Invalid benchmark workload")
    fixed=len(record(0,path=b"src/00000-"))
    if len(MAGIC)+n*(fixed+width)>MAX_INPUT:
        raise ValueError("Benchmark frame too large")
    return MAGIC+b"".join(record(i%unique,path=f"src/{i%unique:05}-".encode()+b"x"*width)
                          for i in range(n))


def benchmark(commands, n, unique, width, repeats):
    frame=benchmark_frame(n,unique,width,repeats)
    expected=canonicalize_frame(frame)
    python={"python":canonicalize_frame,"pythonMemoized":canonicalize_frame_memoized}
    names=list(python)+list(commands)
    end_to_end={name:[] for name in names}
    kernel={name:[] for name in names}
    loops=max(2,min(200,1000//n))
    for sample in range(repeats):
        order=names[sample%len(names):]+names[:sample%len(names)]
        for name in order:
            start=time.perf_counter_ns()
            if name in python:
                value=python[name](frame)
            else:
                result=invoke(commands[name],frame)
                if result.returncode!=0: raise RuntimeError("Native process failed")
                value=result.stdout
            elapsed=time.perf_counter_ns()-start
            if value!=expected or elapsed<=0: raise RuntimeError("Timed output mismatch")
            end_to_end[name].append(elapsed)
            if name in python:
                start=time.perf_counter_ns()
                for _ in range(loops):
                    if python[name](frame)!=expected: raise RuntimeError("Kernel mismatch")
                ns=time.perf_counter_ns()-start
            else:
                result=invoke(commands[name],frame,loops)
                if result.returncode!=0 or result.stdout!=expected:
                    raise RuntimeError("Native kernel mismatch")
                ns=int(result.stderr.strip())
            if ns<=0: raise RuntimeError("Invalid kernel timing")
            kernel[name].append(ns/loops)
    return {"requests":n,"unique":unique,"pathPayloadBytes":width,"inputBytes":len(frame),
            "iterationsPerKernelSample":loops,"equivalent":True,
            "endToEnd":{k:summarize(v) for k,v in end_to_end.items()},
            "kernel":{k:summarize(v) for k,v in kernel.items()}}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("rust","cpp","asm"):
        parser.add_argument("--"+name,required=True,type=Path)
    parser.add_argument("--source-sha",required=True)
    parser.add_argument("--repeats",type=int,default=11)
    args=parser.parse_args()
    if len(args.source_sha)!=40 or any(c not in "0123456789abcdef" for c in args.source_sha):
        raise ValueError("Pinned SHA required")
    if not 7<=args.repeats<=31: raise ValueError("Invalid repeat count")
    binaries={k:getattr(args,k).resolve(strict=True) for k in ("rust","cpp","asm")}
    commands={"rust":[str(binaries["rust"])],"rustMemoized":[str(binaries["rust"]),"--memoized"],
              "cpp":[str(binaries["cpp"])],"cppAsm":[str(binaries["asm"])]}
    count=differential(commands)
    reports=[benchmark(commands,*work,args.repeats) for work in WORKLOADS]
    print(json.dumps({"schema":"APNC1-COMPARE-1","observation":"SYNTHETIC",
        "sourceSha":args.source_sha,"environment":platform.platform(),"pythonVersion":platform.python_version(),
        "binarySha256":{k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in binaries.items()},
        "differentialCasesPerBackend":count,"reports":reports,"hostSpeedup":None,
        "productionEnabled":False,"asmScope":"forbidden path byte scanner in C++ pipeline"},
        sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
