"""AP-112.b: experimental same-runner GCC O2/O3/LTO/PGO comparison.

Training and evaluation use separate deterministic workloads. This experiment
does not enable a production backend or establish host throughput.
"""
import argparse
import json
from pathlib import Path
import platform
import re
import subprocess
import time

from autopilot.native_build_evidence import _digest
from autopilot.native_compare import benchmark, benchmark_frame, differential, invoke
from autopilot.native_identity import canonicalize_frame

TRAINING=((64,8,31),(512,256,47),(1200,12,101))
EVALUATION=((3,3,16),(270,27,64),(2700,270,64),(270,270,1024))
BASE_FLAGS=("-std=c++20","-Wall","-Wextra","-Werror")
PROFILE_FLAGS={"o2":("-O2",),"o3":("-O3",),"lto":("-O3","-flto")}
ROOT=Path(__file__).resolve().parents[1]


def training_frames():
    if set(TRAINING)&set(EVALUATION):
        raise ValueError("PGO training and evaluation overlap")
    return [benchmark_frame(*work,1) for work in TRAINING]


def compile_variant(compiler, source, output, flags):
    start=time.perf_counter_ns()
    subprocess.run([str(compiler),*BASE_FLAGS,*flags,str(source),"-o",str(output)],
                   check=True,timeout=180,capture_output=True)
    elapsed=time.perf_counter_ns()-start
    if elapsed<=0:
        raise RuntimeError("Invalid compile observation")
    return {"buildNs":elapsed,**_digest(output)}


def train(binary):
    import hashlib
    records=[]
    for workload,frame in zip(TRAINING,training_frames(),strict=True):
        expected=canonicalize_frame(frame)
        result=invoke([str(binary)],frame,50)
        if result.returncode!=0 or result.stdout!=expected:
            raise RuntimeError("PGO training parity failed")
        records.append({"workload":list(workload),"inputSha256":hashlib.sha256(frame).hexdigest(),
                        "iterations":50})
    return records


def profile_inventory(directory):
    files=sorted(directory.rglob("*.gcda"))
    if not 1<=len(files)<=64:
        raise ValueError("Missing or excessive GCC profile data")
    return [{"path":p.relative_to(directory).as_posix(),**_digest(p)} for p in files]


def compare(*, compiler, output, source_sha, repeats=11):
    if not isinstance(source_sha,str) or not re.fullmatch(r"[a-f0-9]{40}",source_sha):
        raise ValueError("Pinned source SHA required")
    if type(repeats) is not int or not 11<=repeats<=31:
        raise ValueError("Expected 11–31 timing samples")
    compiler=Path(compiler)
    if not compiler.is_absolute():
        raise ValueError("Explicit absolute GCC executable required")
    source=ROOT/"native/identity/cpp/main.cpp"
    actual=subprocess.run(["git","rev-parse","HEAD"],cwd=ROOT,check=True,
                          capture_output=True,text=True,timeout=10).stdout.strip()
    if actual!=source_sha:
        raise ValueError("Source SHA mismatch")
    subprocess.run(["git","diff","--quiet",source_sha,"--","native/identity","autopilot"],
                   cwd=ROOT,check=True,timeout=10)
    output=Path(output).resolve()
    output.mkdir(mode=0o700,parents=False,exist_ok=False)
    compiler_version=subprocess.run([str(compiler),"--version"],check=True,
                                    capture_output=True,text=True,timeout=10).stdout
    build={}
    commands={}
    for name,flags in PROFILE_FLAGS.items():
        binary=output/name
        build[name]={"flags":list(flags),**compile_variant(compiler,source,binary,flags)}
        commands[name]=[str(binary)]
    profile=output/"profile"
    profile.mkdir(mode=0o700)
    binary=output/"pgo"
    generate=("-O3","-flto","-fprofile-generate="+str(profile))
    training_build=compile_variant(compiler,source,binary,generate)
    training=train(binary)
    inventory=profile_inventory(profile)
    use=("-O3","-flto","-fprofile-use="+str(profile),"-fprofile-correction",
         "-Werror=missing-profile","-Werror=coverage-mismatch")
    build["pgo"]={"flags":["-O3","-flto","-fprofile-use=<profile>","-fprofile-correction",
                            "-Werror=missing-profile","-Werror=coverage-mismatch"],
                  **compile_variant(compiler,source,binary,use)}
    commands["pgo"]=[str(binary)]
    cases=differential(commands)
    reports=[benchmark(commands,*work,repeats) for work in EVALUATION]
    for name,cmd in commands.items():
        if _digest(Path(cmd[0]))["sha256"]!=build[name]["sha256"]:
            raise ValueError("Benchmarked executable changed")
    return {"schema":"AP112-PGO-1","observation":"SYNTHETIC","sourceSha":source_sha,
            "architecture":platform.machine(),"environment":platform.platform(),
            "compiler":compiler_version,"builds":build,"trainingBuild":training_build,
            "training":training,"profileInventory":inventory,"differentialCasesPerBackend":cases,
            "reports":reports,"hostSpeedup":None,"productionEnabled":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler",required=True)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--source-sha",required=True)
    parser.add_argument("--repeats",type=int,default=11)
    args=parser.parse_args()
    print(json.dumps(compare(compiler=args.compiler,output=args.output,source_sha=args.source_sha,
                             repeats=args.repeats),sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
