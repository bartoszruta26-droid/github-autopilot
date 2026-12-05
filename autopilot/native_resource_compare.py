"""Isolated Linux resource measurements; no host, battery or thermal claims."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import math
import json
import os
from pathlib import Path
import platform
import resource
import time

from autopilot.native_compare import summarize
from autopilot.native_ffi import NativeIdentity
from autopilot.native_ffi_compare import differential, boundary
from autopilot.native_identity import canonicalize_frame, canonicalize_frame_memoized
from autopilot.native_parallel_compare import fixtures, verified_batch, fixture_digest

WORKLOADS={"small":(27,27,3),"large":(27,2700,270)}

def snapshot():
    r=resource.getrusage(resource.RUSAGE_SELF)
    cpu=r.ru_utime+r.ru_stime
    if not math.isfinite(cpu) or cpu<0 or type(r.ru_maxrss) is not int or r.ru_maxrss<=0:
        raise RuntimeError("Invalid resource observation")
    return cpu,r.ru_maxrss

def measure_resources(fn, dimensions, workers, repeats):
    if platform.system()!="Linux":
        raise RuntimeError("RSS units only defined here for Linux")
    if not callable(fn):
        raise ValueError("Callable backend required")
    affinity=len(os.sched_getaffinity(0))
    if type(workers) is not int or workers not in (1,4) or workers>affinity or type(repeats) is not int or not 11<=repeats<=31:
        raise ValueError("Invalid worker count or sample budget")
    frames=fixtures(*dimensions)
    expected=tuple(map(canonicalize_frame,frames))
    expected_bytes=sum(map(len,expected))
    _,initial_peak=snapshot()
    start=time.perf_counter_ns()
    pool=ThreadPoolExecutor(max_workers=workers) if workers>1 else None
    samples=[]
    try:
        if verified_batch(fn,frames,expected,workers,pool=pool)!=expected_bytes:
            raise RuntimeError("Warmup mismatch")
        warmup=time.perf_counter_ns()-start
        cpu_before,_=snapshot()
        for _ in range(repeats):
            start=time.perf_counter_ns()
            if verified_batch(fn,frames,expected,workers,pool=pool)!=expected_bytes:
                raise RuntimeError("Measured batch mismatch")
            elapsed=time.perf_counter_ns()-start
            if elapsed<=0:
                raise RuntimeError("Invalid timing")
            samples.append(elapsed)
        cpu_after,_=snapshot()
    finally:
        start=time.perf_counter_ns()
        if pool is not None:
            pool.shutdown(wait=True)
        shutdown=time.perf_counter_ns()-start
    _,peak=snapshot()
    if (not all(math.isfinite(x) and x>=0 for x in (cpu_before,cpu_after))
        or cpu_after<cpu_before or peak<initial_peak or warmup<=0 or shutdown<0):
        raise RuntimeError("Invalid resource observation")
    stats=summarize(samples)
    return {"framesPerBatch":dimensions[0],"rowsPerFrame":dimensions[1],
            "uniquePerFrame":dimensions[2],"workers":workers,
            "mode":"serial" if workers==1 else "persistent",
            "timings":stats,"medianVerifiedFramesPerSecond":dimensions[0]*1e9/stats["medianNs"],
            "fixtureSha256":fixture_digest(frames),
            "equivalent":True,"startupAndWarmupNs":warmup,"shutdownNs":shutdown,
            "cpuSeconds":cpu_after-cpu_before,"initialPeakRssKiB":initial_peak,
            "peakRssKiB":peak,"rssScope":"whole isolated Linux process, includes interpreter, library and fixtures",
            "energyJoules":None,"temperatureC":None,"hostSpeedup":None,"productionEnabled":False}

def check_modes(fn,lib):
    # The differential harness is the independent oracle; don't prevalidate
    # invalid frames in Python before calling the native rejection path.
    checks={"python":fn} if lib is None else {
        str(reuse):lambda x,reuse=reuse:lib.canonicalize(x,reuse=reuse)
        for reuse in (True,False)}
    return differential(checks)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend",choices=("python","rust","cpp","optimized"),required=True)
    parser.add_argument("--library",type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--source-sha",required=True)
    parser.add_argument("--workload",choices=tuple(WORKLOADS),default="small")
    parser.add_argument("--workers",type=int,default=1)
    parser.add_argument("--check-only",action="store_true")
    args=parser.parse_args()
    if len(args.source_sha)!=40 or any(c not in "0123456789abcdef" for c in args.source_sha):
        raise ValueError("Exact source SHA required")
    arch=platform.machine()
    lib=None
    capabilities=None
    if args.backend=="python":
        if args.library or args.sha256:
            raise ValueError("Unexpected library for Python")
        fn=canonicalize_frame_memoized
    else:
        if not args.library or not args.sha256:
            raise ValueError("Native library and digest required")
        lib=NativeIdentity(args.library,expected_sha256=args.sha256)
        fn=lib.canonicalize
        if args.backend=="optimized":
            if arch not in ("aarch64","x86_64"):
                raise RuntimeError("Unverified optimized architecture")
            cap=lib.lib.apnc_neon_scan_capabilities if arch=="aarch64" else lib.lib.apnc_experimental_scan_capabilities
            cap.argtypes=[];cap.restype=ctypes.c_uint
            capabilities=cap()
            if arch=="aarch64" and capabilities!=1:
                raise RuntimeError("ARM NEON unavailable; no vector measurement")
            if arch=="x86_64" and capabilities not in (1,3,5,7):
                raise RuntimeError("Unexpected x86 capability mask")
    base={"schema":"APNC1-RESOURCES-1","observation":"SYNTHETIC",
          "sourceSha":args.source_sha,"architecture":arch,
          "environment":platform.platform(),"backend":args.backend,
          "librarySha256":args.sha256,"capabilityMask":capabilities,
          "affinityCpuCount":len(os.sched_getaffinity(0)),
          "logicalCpuCount":os.cpu_count()}
    if args.check_only:
        base.update({"checkOnly":True,"referenceCasesPerMode":check_modes(fn,lib),
                     "boundaryChecks":None if lib is None else boundary(lib)})
    else:
        base.update(measure_resources(fn,WORKLOADS[args.workload],args.workers,11))
        base.update({"checkOnly":False,"workload":args.workload})
    print(json.dumps(base,sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
