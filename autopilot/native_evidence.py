"""Validate synthetic APNC1 reports against exact source, binaries and samples.

This is an experimental evidence gate, not a signature, deployment decision,
host speedup measurement or authorization mechanism.
"""
import argparse
import json
import math
import os
import stat
import re
from pathlib import Path
from autopilot.native_build_evidence import _digest, _identity
from autopilot.native_compare import WORKLOADS, benchmark_frame, fixtures, summarize

PROCESS_BACKENDS={"python","pythonMemoized","rust","rustMemoized","cpp","cppAsm"}
FFI_BACKENDS={"python","pythonMemoized","rustFfi","rustMemoizedFfi","cppFfi",
              "cppAsmFfi","cppAsmLegacyCopy","cppAsmWorkspace"}
ARTIFACTS={"rust","cpp","asm"}
HEX40=re.compile(r"[0-9a-f]{40}")
HEX64=re.compile(r"[0-9a-f]{64}")


def _require(condition, label):
    if not condition:
        raise ValueError("Invalid native evidence: "+label)


def _timing_groups(groups, expected_backends, repeats):
    _require(isinstance(groups,dict) and set(groups)==expected_backends,"backend coverage")
    for item in groups.values():
        _require(isinstance(item,dict) and set(item)=={"samples","medianNs","p95Ns","rawNs"},
                 "timing shape")
        raw=item["rawNs"]
        _require(isinstance(raw,list) and len(raw)==repeats,"raw sample count")
        computed=summarize(raw)
        _require(type(item["samples"]) is int and item["samples"]==computed["samples"],"samples")
        for key in ("medianNs","p95Ns"):
            _require(type(item[key]) in (int,float) and item[key]==computed[key],key)


def validate_report(report, *, source_sha, digests, repeats, expected_schema=None):
    """Raise on incomplete, inconsistent or non-synthetic candidate evidence."""
    _require(isinstance(report,dict),"report shape")
    _require(isinstance(source_sha,str) and HEX40.fullmatch(source_sha),"expected SHA")
    _require(report.get("sourceSha")==source_sha,"source SHA")
    _require(report.get("observation")=="SYNTHETIC" and report.get("productionEnabled") is False
             and "hostSpeedup" in report and report["hostSpeedup"] is None,"scope")
    _require(type(repeats) is int and 7<=repeats<=31,"repeat policy")
    _require(isinstance(digests,dict) and set(digests)==ARTIFACTS and
             all(isinstance(v,str) and HEX64.fullmatch(v) for v in digests.values()),"expected digests")
    schema=report.get("schema")
    _require(schema in ("APNC1-COMPARE-1","APNC1-FFI-2"),"schema")
    if expected_schema is not None:
        _require(expected_schema in ("APNC1-COMPARE-1","APNC1-FFI-2") and schema==expected_schema,"expected schema")
    ffi=schema=="APNC1-FFI-2"
    _require(report.get("librarySha256" if ffi else "binarySha256")==digests,"artifact identity")
    _require(type(report.get("differentialCasesPerBackend")) is int and
             report["differentialCasesPerBackend"]==sum(1 for _ in fixtures()),"differential coverage")
    if ffi:
        _require(report.get("boundaryChecks")==dict.fromkeys(ARTIFACTS,11),"ABI coverage")
        loads=report.get("initialLoadIncludingDigestNs")
        _require(isinstance(loads,dict) and set(loads)==ARTIFACTS and
                 all(type(v) is int and 0<v<=2**64-1 for v in loads.values()),"initial load")
    reports=report.get("reports")
    _require(isinstance(reports,list) and len(reports)==len(WORKLOADS),"workload coverage")
    for item,work in zip(reports,WORKLOADS):
        n,u,w=work
        _require(isinstance(item,dict) and item.get("equivalent") is True,"equivalence")
        for key,val in (("requests",n),("unique",u),("pathPayloadBytes",w),
                        ("inputBytes",len(benchmark_frame(*work,repeats))),
                        ("iterationsPerSample" if ffi else "iterationsPerKernelSample",
                         max(2,min(200,1000//n)))):
            _require(type(item.get(key)) is int and item[key]==val,key)
        if ffi:
            _timing_groups(item.get("timings"),FFI_BACKENDS,repeats)
        else:
            for group in ("endToEnd","kernel"):
                _timing_groups(item.get(group),PROCESS_BACKENDS,repeats)


def validate_provenance(receipt, *, source_sha, tree_sha, run_id, run_attempt, job):
    """Match the receipt to independently supplied exact CI identity."""
    _require(all(isinstance(x,str) and HEX40.fullmatch(x) for x in (source_sha,tree_sha)),
             "expected source/tree")
    _require(type(run_id) is int and run_id>0 and type(run_attempt) is int and run_attempt>0,
             "expected run identity")
    _require(isinstance(job,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}",job),"expected job")
    expected=dict(headSha=source_sha,treeSha=tree_sha,runId=run_id,runAttempt=run_attempt,job=job)
    _require(isinstance(receipt,dict) and set(receipt)==set(expected),"provenance shape")
    _require(all(type(receipt[k]) is type(v) and receipt[k]==v for k,v in expected.items()),
             "provenance identity")


def _unique_pairs(pairs):
    result={}
    for key,value in pairs:
        _require(key not in result,"duplicate JSON key")
        result[key]=value
    return result


def _invalid_constant(value):
    raise ValueError("Nonfinite JSON constant")


def _finite_float(value):
    number=float(value)
    _require(math.isfinite(number),"finite JSON number")
    return number


def load_json(path, limit):
    """Bound and validate one stable regular-file snapshot before JSON parsing."""
    _require(type(limit) is int and 1<=limit<=2*1024*1024,"JSON limit")
    path=Path(path)
    try:
        initial=path.lstat()
        _require(stat.S_ISREG(initial.st_mode) and 1<=initial.st_size<=limit,"JSON file")
        _require(hasattr(os,"O_NOFOLLOW") and hasattr(os,"O_NONBLOCK"),"safe descriptor flags")
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            before=os.fstat(fd)
            _require(_identity(before)==_identity(initial),"JSON initial identity")
            chunks=[]
            remaining=before.st_size
            while remaining:
                chunk=os.read(fd,min(remaining,65536))
                _require(bool(chunk),"JSON truncation")
                chunks.append(chunk)
                remaining-=len(chunk)
            _require(not os.read(fd,1) and _identity(before)==_identity(os.fstat(fd))
                     and _identity(before)==_identity(path.lstat()),"JSON file changed")
        finally:
            os.close(fd)
    except OSError as exc:
        raise ValueError("Invalid native evidence: JSON file read") from exc
    try:
        return json.loads(b"".join(chunks),object_pairs_hook=_unique_pairs,
                          parse_constant=_invalid_constant,parse_float=_finite_float)
    except RecursionError as exc:
        raise ValueError("Invalid native evidence: excessive JSON nesting") from exc


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report",required=True,type=Path)
    parser.add_argument("--source-sha",required=True)
    parser.add_argument("--repeats",required=True,type=int)
    parser.add_argument("--schema",required=True,choices=("APNC1-COMPARE-1","APNC1-FFI-2"))
    parser.add_argument("--provenance",required=True,type=Path)
    parser.add_argument("--tree-sha",required=True)
    parser.add_argument("--run-id",required=True,type=int)
    parser.add_argument("--run-attempt",required=True,type=int)
    parser.add_argument("--job",required=True)
    for name in sorted(ARTIFACTS):
        parser.add_argument("--"+name,required=True,type=Path)
    args=parser.parse_args()
    validate_provenance(load_json(args.provenance,4096),source_sha=args.source_sha,
                        tree_sha=args.tree_sha,run_id=args.run_id,run_attempt=args.run_attempt,job=args.job)
    report=load_json(args.report,2*1024*1024)
    digests={name:_digest(getattr(args,name))["sha256"] for name in ARTIFACTS}
    validate_report(report,source_sha=args.source_sha,digests=digests,repeats=args.repeats,
                    expected_schema=args.schema)
    print("Validated synthetic native evidence; no production decision")


if __name__=="__main__":
    main()
