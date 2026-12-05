"""Isolated AP-105.a benchmark of local independent APNC1 computations.

Threads are local fixture workers, not agents, GitHub tasks or host capacity.
No shared workspace or external effects; the complete batch must match oracle.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import platform
import time

from autopilot.native_compare import summarize
from autopilot.native_ffi import NativeIdentity
from autopilot.native_identity import MAGIC, MAX_INPUT, canonicalize_frame, canonicalize_frame_memoized
from autopilot.native_identity_check import record

MAX_BATCH_BYTES = 16 * 1024 * 1024
MAX_BACKENDS = 8
WORKERS = (1, 2, 4, 8, 16)
WORKLOADS = ((27, 27, 3), (108, 270, 27), (27, 2700, 270))


def fixtures(jobs, rows, unique):
    if any(type(x) is not int for x in (jobs, rows, unique)):
        raise ValueError("Integer fixture dimensions required")
    if not 1 <= jobs <= 108 or not 1 <= unique <= rows <= 2700:
        raise ValueError("Fixture outside bounds")
    # Fixed-width fixture paths and bounded record indices make this exact.
    row_bytes = len(record(0, path=b"src/job-000/item-00000.py"))
    frame_bytes = len(MAGIC) + rows * row_bytes
    if frame_bytes > MAX_INPUT or jobs * frame_bytes > MAX_BATCH_BYTES:
        raise ValueError("Fixture byte budget exceeded")
    frames = tuple(MAGIC + b"".join(record(i % unique,
                  path=f"src/job-{j:03}/item-{i % unique:05}.py".encode())
                  for i in range(rows)) for j in range(jobs))
    if any(len(frame) > MAX_INPUT for frame in frames):
        raise ValueError("Oversized fixture")
    return frames


def verified_batch(fn, frames, expected, workers, *, pool=None):
    if type(workers) is not int or workers not in WORKERS or not frames or len(frames) != len(expected):
        raise ValueError("Invalid batch")
    def check(pair):
        frame, wanted = pair
        got = fn(frame)
        if type(got) is not bytes or got != wanted:
            raise RuntimeError("Parallel output mismatch")
        return len(got)

    pairs = tuple(zip(frames, expected))
    if workers == 1:
        if pool is not None:
            raise ValueError('Serial batch does not use a pool')
        return sum(map(check, pairs))
    if pool is not None:
        return sum(pool.map(check, pairs))
    # Pool startup, scheduling, transfer, verification and shutdown are timed.
    # Each call allocates its own output; do not share retained FFI workspaces.
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return sum(pool.map(check, pairs))


def fixture_digest(frames):
    digest = hashlib.sha256()
    for frame in frames:
        digest.update(frame)
    return digest.hexdigest()


def benchmark(backends, jobs, rows, unique, repeats):
    if type(repeats) is not int or not 1 <= repeats <= 31:
        raise ValueError("Invalid repeats")
    if not isinstance(backends, dict) or not 1 <= len(backends) <= MAX_BACKENDS:
        raise ValueError("Invalid backend count")
    if any(not isinstance(name, str) or not name.strip() or len(name)>64
           or any(ord(c)<32 or ord(c)==127 for c in name) or not callable(fn)
           for name, fn in backends.items()):
        raise ValueError("Invalid backend")
    frames = fixtures(jobs, rows, unique)
    expected = tuple(canonicalize_frame(frame) for frame in frames)
    expected_bytes = sum(map(len, expected))
    variants = [(name, workers) for name in backends for workers in WORKERS]
    samples = {(name, workers, mode): [] for name,workers in variants
               for mode in (("serial",) if workers==1 else ("fresh","persistent"))}
    overhead = {}
    # Only one persistent pool is live at a time; cold/warm pairs alternate.
    for name, workers in variants:
        fn=backends[name]
        def measure(mode,pool=None):
            start=time.perf_counter_ns()
            checked=verified_batch(fn,frames,expected,workers,pool=pool)
            ns=time.perf_counter_ns()-start
            if checked!=expected_bytes or ns<=0:
                raise RuntimeError("Invalid verified batch")
            samples[name,workers,mode].append(ns)
        if workers==1:
            for _ in range(repeats):
                measure("serial")
            continue
        start=time.perf_counter_ns()
        pool=ThreadPoolExecutor(max_workers=workers)
        try:
            if verified_batch(fn,frames,expected,workers,pool=pool)!=expected_bytes:
                raise RuntimeError("Warmup mismatch")
            warmup=time.perf_counter_ns()-start
            for rep in range(repeats):
                if rep%2:
                    measure("persistent",pool)
                    measure("fresh")
                else:
                    measure("fresh")
                    measure("persistent",pool)
        finally:
            end=time.perf_counter_ns()
            pool.shutdown(wait=True)
            shutdown=time.perf_counter_ns()-end
        overhead[name,workers]=(warmup,shutdown)
    reports=[]
    for (name,workers,mode),values in samples.items():
        stats=summarize(values)
        warmup,shutdown=overhead.get((name,workers),(None,None))
        reports.append({"backend":name,"workers":workers,"mode":mode,**stats,
                        "persistentStartupAndWarmupNs":warmup if mode=="persistent" else None,
                        "persistentShutdownNs":shutdown if mode=="persistent" else None,
                        "medianVerifiedFramesPerSecond":jobs*1e9/stats["medianNs"],
                        "medianVerifiedRowsPerSecond":jobs*rows*1e9/stats["medianNs"]})
    return {"framesPerBatch": jobs, "rowsPerFrame": rows, "uniquePerFrame": unique,
            "inputBytesPerBatch": sum(map(len, frames)), "verifiedOutputBytesPerBatch": expected_bytes,
            "fixtureSha256": fixture_digest(frames),
            "equivalent": True, "reports": reports}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("rust", "cpp", "asm", "adaptive"):
        parser.add_argument("--" + name, required=True, type=Path)
        parser.add_argument("--" + name + "-sha256", required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--repeats", type=int, default=11)
    args = parser.parse_args()
    if len(args.source_sha) != 40 or any(c not in "0123456789abcdef" for c in args.source_sha):
        raise ValueError("Exact source SHA required")
    if not 7 <= args.repeats <= 31:
        raise ValueError("Invalid repeats")
    libs = {name: NativeIdentity(getattr(args, name),
             expected_sha256=getattr(args, name + "_sha256")) for name in ("rust", "cpp", "asm", "adaptive")}
    backends = {"pythonMemoized": canonicalize_frame_memoized,
                "rustFfi": libs["rust"].canonicalize, "cppFfi": libs["cpp"].canonicalize,
                "cppAsmFfi": libs["asm"].canonicalize,"adaptiveFfi":libs["adaptive"].canonicalize}
    report = {"schema": "APNC1-PARALLEL-2", "observation": "SYNTHETIC",
              "sourceSha": args.source_sha, "environment": platform.platform(),
              "pythonVersion": platform.python_version(),
              "logicalCpuCount": os.cpu_count(),
              "affinityCpuCount": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
              "librarySha256": {name: getattr(args, name + "_sha256") for name in libs},
              "timingScope": "fresh includes startup/shutdown; persistent excludes separately measured startup+warmup/shutdown; serial direct; every batch verified",
              "reports": [benchmark(backends, *w, args.repeats) for w in WORKLOADS],
              "hostSpeedup": None, "productionEnabled": False}
    print(json.dumps(report, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
