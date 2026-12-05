"""Strict parser for local synthetic SIMD timing CSV; not host performance."""
import csv
import math
import statistics

LENGTHS=(16,32,48,63,64,65,128,256,1024,4096)
SAMPLES=11
CASE_COUNT=64*(194+193*3*256)+194+193
MAX_CSV_BYTES=256*1024


def parse_samples(raw):
    if type(raw) is not str or len(raw)>MAX_CSV_BYTES or not raw.isascii():
        raise ValueError("Invalid bounded SIMD CSV")
    lines=raw.splitlines()
    if len(lines)<4 or lines[0] not in ("avx2_available,0","avx2_available,1") or lines[1] not in ("avx512bw_available,0","avx512bw_available,1"):
        raise ValueError("Missing SIMD capability evidence")
    avx2=lines[0].endswith(",1")
    avx512=lines[1].endswith(",1")
    variants={"scalar","sse2_asm","adaptive_experiment"}
    if avx2: variants.add("avx2_intrinsics")
    if avx512: variants.add("avx512_intrinsics")
    index=2+len(variants)
    if len(lines)!=index+1+len(LENGTHS)*len(variants)*SAMPLES or lines[index]!="length,variant,sample,ns_per_call":
        raise ValueError("Unexpected SIMD CSV shape")
    counts={}
    for row in csv.reader(lines[2:index],strict=True):
        if len(row)!=3 or row[0]!="verified" or row[1] not in variants or row[1] in counts or row[2]!=str(CASE_COUNT):
            raise ValueError("Missing, duplicate or invalid equivalence count")
        counts[row[1]]=CASE_COUNT
    if set(counts)!=variants:
        raise ValueError("Incomplete SIMD equivalence")
    data={}
    for row in csv.reader(lines[index+1:],strict=True):
        if len(row)!=4 or row[0] not in {str(n) for n in LENGTHS} or row[1] not in variants or row[2] not in {str(n) for n in range(SAMPLES)}:
            raise ValueError("Unexpected SIMD sample identity")
        key=(int(row[0]),row[1])
        sample=int(row[2])
        ns=float(row[3])
        group=data.setdefault(key,{})
        if not math.isfinite(ns) or ns<=0 or sample in group:
            raise ValueError("Duplicate or invalid SIMD timing")
        group[sample]=ns
    if set(data)!={(n,v) for n in LENGTHS for v in variants}:
        raise ValueError("Incomplete SIMD workloads")
    report=[]
    for (n,v),samples in sorted(data.items()):
        if set(samples)!=set(range(SAMPLES)):
            raise ValueError("Incomplete SIMD samples")
        raw_ns=[samples[i] for i in range(SAMPLES)]
        sorted_ns=sorted(raw_ns)
        report.append({"length":n,"variant":v,"samples":SAMPLES,
                       "medianNs":statistics.median(raw_ns),
                       "p95Ns":sorted_ns[math.ceil(.95*SAMPLES)-1],
                       "rawNs":raw_ns})
    return {"avx2Available":avx2,"avx512bwAvailable":avx512,
            "verifiedCases":counts,"report":report}
