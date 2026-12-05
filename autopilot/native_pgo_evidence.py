"""Independent evidence gate for the AP-112.b synthetic compiler experiment."""
import argparse
import hashlib
from pathlib import Path
from autopilot.native_build_evidence import _digest
from autopilot.native_compare import benchmark_frame,fixtures
from autopilot.native_evidence import _require,_timing_groups,HEX40,HEX64,read_json,validate_provenance
from autopilot.native_pgo_compare import TRAINING,EVALUATION,PROFILE_FLAGS,profile_inventory

NAMES={"o2","o3","lto","pgo"}
BACKENDS=NAMES|{"python","pythonMemoized"}
PGO_FLAGS=["-O3","-flto","-fprofile-use=<profile>","-fprofile-correction",
           "-Werror=missing-profile","-Werror=coverage-mismatch"]


def _build(row,expected=None):
    _require(isinstance(row,dict),"build metadata")
    _require(type(row.get("buildNs")) is int and 0<row["buildNs"]<=2**64-1,"build time")
    _require(type(row.get("bytes")) is int and 0<row["bytes"]<=64*1024*1024,"binary bytes")
    _require(isinstance(row.get("sha256"),str) and HEX64.fullmatch(row["sha256"]),"binary digest")
    if expected is not None:
        _require(all(type(row[k]) is type(v) and row[k]==v for k,v in expected.items()),"binary identity")


def validate_pgo(report,*,source_sha,architecture,artifacts,profiles,repeats):
    _require(isinstance(report,dict),"PGO report")
    _require(isinstance(source_sha,str) and HEX40.fullmatch(source_sha),"expected source SHA")
    _require(report.get("schema")=="AP112-PGO-1" and report.get("sourceSha")==source_sha,"source/schema")
    _require(architecture in ("x86_64","aarch64") and report.get("architecture")==architecture,"architecture")
    _require(report.get("observation")=="SYNTHETIC" and report.get("productionEnabled") is False
             and "hostSpeedup" in report and report["hostSpeedup"] is None,"scope")
    _require(type(repeats) is int and 11<=repeats<=31,"repeat policy")
    _require(isinstance(artifacts,dict) and set(artifacts)==NAMES,"artifact coverage")
    builds=report.get("builds")
    _require(isinstance(builds,dict) and set(builds)==NAMES,"build coverage")
    for name in sorted(NAMES):
        _build(builds[name],artifacts[name])
        flags=PGO_FLAGS if name=="pgo" else list(PROFILE_FLAGS[name])
        _require(builds[name].get("flags")==flags,"compiler flags")
    # The instrumented binary is overwritten by the final build; its receipt
    # is only metadata, not an independently retained training binary.
    _build(report.get("trainingBuild"))
    _require(isinstance(profiles,list) and 1<=len(profiles)<=64
             and report.get("profileInventory")==profiles,"profile data")
    _require(not (set(TRAINING)&set(EVALUATION)),"disjoint training")
    expected_training=[{"workload":list(w),"inputSha256":hashlib.sha256(benchmark_frame(*w,1)).hexdigest(),
                        "iterations":50} for w in TRAINING]
    _require(report.get("training")==expected_training,"training identity")
    _require(type(report.get("differentialCasesPerBackend")) is int and
             report["differentialCasesPerBackend"]==sum(1 for _ in fixtures()),"differential coverage")
    rows=report.get("reports")
    _require(isinstance(rows,list) and len(rows)==len(EVALUATION),"evaluation coverage")
    for row,w in zip(rows,EVALUATION,strict=True):
        n,u,width=w
        _require(isinstance(row,dict) and row.get("equivalent") is True,"equivalence")
        for key,value in (("requests",n),("unique",u),("pathPayloadBytes",width),
                          ("inputBytes",len(benchmark_frame(*w,repeats))),
                          ("iterationsPerKernelSample",max(2,min(200,1000//n)))):
            _require(type(row.get(key)) is int and row[key]==value,key)
        for group in ("endToEnd","kernel"):
            _timing_groups(row.get(group),BACKENDS,repeats)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("report","provenance","build-dir"):
        parser.add_argument("--"+key,required=True,type=Path)
    for key in ("source-sha","tree-sha","architecture","job"):
        parser.add_argument("--"+key,required=True)
    for key in ("run-id","run-attempt","repeats"):
        parser.add_argument("--"+key,required=True,type=int)
    a=parser.parse_args()
    provenance=read_json(a.provenance,16384)
    _require(isinstance(provenance,dict) and provenance.get("architecture")==a.architecture,"provenance architecture")
    validate_provenance({k:v for k,v in provenance.items() if k!="architecture"},
                        head_sha=a.source_sha,tree_sha=a.tree_sha,run_id=a.run_id,
                        run_attempt=a.run_attempt,job=a.job)
    validate_pgo(read_json(a.report),source_sha=a.source_sha,architecture=a.architecture,
                 artifacts={k:_digest(a.build_dir/k) for k in NAMES},
                 profiles=profile_inventory(a.build_dir/"profile"),repeats=a.repeats)
    print("Validated exact synthetic PGO evidence; no production promotion")


if __name__=="__main__":
    main()
