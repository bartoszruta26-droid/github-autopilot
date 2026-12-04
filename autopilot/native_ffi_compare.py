"""Run trusted, exact-checkout shared library experiment inside CI."""
import argparse
import ctypes
import hashlib
import json
import platform
import time
from pathlib import Path
from autopilot.native_compare import fixtures, WORKLOADS, summarize
from autopilot.native_identity import canonicalize_frame, canonicalize_frame_memoized, MAGIC, MAX_INPUT
from autopilot.native_identity_check import record
from autopilot.native_ffi import NativeIdentity, FfiWorkspace, reference_checked

def differential(backends):
    count=0
    for frame in fixtures():
        try: expected=canonicalize_frame(frame)
        except ValueError: expected=None
        for name,fn in backends.items():
            try: value=fn(frame)
            except ValueError: value=None
            if value!=expected:
                raise RuntimeError(f"{name}: mismatch at case {count}")
        count+=1
    return count

def boundary(lib):
    frame=MAGIC+record(0)
    out=ctypes.create_string_buffer(b"Z"*len(frame),len(frame))
    length=ctypes.c_size_t(999)
    status=lib.call(frame,len(frame),out,1,ctypes.byref(length),1)
    if status!=4 or length.value or out.raw!=b"Z"*len(frame):
        raise RuntimeError("Capacity boundary failure")
    for mode in (2,3):
        length.value=999
        status=lib.call(frame,len(frame),out,len(frame),ctypes.byref(length),mode)
        if status!=3 or length.value or out.raw!=b"Z"*len(frame):
            raise RuntimeError("Mode boundary failure")
    length.value=999
    status=lib.call(b"BAD",3,out,len(frame),ctypes.byref(length),1)
    if status!=2 or length.value or out.raw!=b"Z"*len(frame):
        raise RuntimeError("Invalid frame changed output")
    length.value=999
    status=lib.call(None,len(frame),out,len(frame),ctypes.byref(length),1)
    if status!=3 or length.value or out.raw!=b"Z"*len(frame):
        raise RuntimeError("Null input failure")
    return 5

def legacy_copy(native,frame):
    """Prior adapter's full-capacity raw copy; same checks and ABI."""
    if type(frame) is not bytes or len(frame)>MAX_INPUT:
        raise ValueError("Invalid APNC1 frame")
    output=ctypes.create_string_buffer(max(1,len(frame)))
    return native._invoke(frame,output,reuse=True,exact_copy=False)

def benchmark(backends, n, unique, width, repeats, *, asm):

    frame=MAGIC+b"".join(record(i%unique,path=f"src/{i%unique:05}-".encode()+b"x"*width) for i in range(n))
    expected=canonicalize_frame(frame)
    loops=max(2,min(200,1000//n))
    workspace=FfiWorkspace(asm,capacity=len(frame))
    backends={**backends,"cppAsmLegacyCopy":lambda x:legacy_copy(asm,x),
              "cppAsmWorkspace":workspace.canonicalize}
    samples={name:[] for name in backends}
    names=list(backends)
    for i in range(repeats):
        order=names[i%len(names):]+names[:i%len(names)]
        for name in order:
            fn=backends[name]
            start=time.perf_counter_ns()
            for _ in range(loops):
                if fn(frame)!=expected:
                    raise RuntimeError("Timed FFI output mismatch")
            ns=time.perf_counter_ns()-start
            if ns<=0: raise RuntimeError("Invalid timing")
            samples[name].append(ns/loops)
    workspace.close()
    return {"requests":n,"unique":unique,"pathPayloadBytes":width,"inputBytes":len(frame),
            "iterationsPerSample":loops,"equivalent":True,
            "timings":{name:summarize(s) for name,s in samples.items()}}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("rust","cpp","asm"):
        parser.add_argument("--"+name,required=True,type=Path)
        parser.add_argument("--"+name+"-sha256",required=True)
    for name in ("adaptive128","adaptive256","adaptive512"):
        parser.add_argument("--"+name,type=Path)
        parser.add_argument("--"+name+"-sha256")
    parser.add_argument("--source-sha",required=True)
    parser.add_argument("--repeats",type=int,default=11)
    args=parser.parse_args()
    if len(args.source_sha)!=40 or any(c not in "0123456789abcdef" for c in args.source_sha):
        raise ValueError("Pinned source SHA required")
    if not 7<=args.repeats<=31: raise ValueError("Invalid repeat count")
    optional=("adaptive128","adaptive256","adaptive512")
    if any(bool(getattr(args,n))!=bool(getattr(args,n+"_sha256")) for n in optional):
        raise ValueError("Both optional library and digest required")
    if any(getattr(args,n) for n in optional) and not all(getattr(args,n) for n in optional):
        raise ValueError("All adaptive ceilings required for comparison")
    libs={}; load_ns={}
    for name in ("rust","cpp","asm")+tuple(n for n in optional if getattr(args,n)):
        start=time.perf_counter_ns()
        libs[name]=NativeIdentity(getattr(args,name),expected_sha256=getattr(args,name+"_sha256"))
        load_ns[name]=time.perf_counter_ns()-start
    backends={"python":canonicalize_frame,"pythonMemoized":canonicalize_frame_memoized,
              "rustFfi":lambda x:libs["rust"].canonicalize(x,reuse=False),
              "rustMemoizedFfi":libs["rust"].canonicalize,
              "cppFfi":libs["cpp"].canonicalize,"cppAsmFfi":libs["asm"].canonicalize}
    capabilities={}
    for name in optional:
        if name not in libs:
            continue
        lib=libs[name]
        cap=lib.lib.apnc_experimental_scan_capabilities
        cap.argtypes=[]; cap.restype=ctypes.c_uint
        capabilities[name]=cap()
        if capabilities[name] not in (1,3,5,7):
            raise RuntimeError("Unexpected CPU capability mask")
        backends[name]=lib.canonicalize
    if len(set(capabilities.values()))>1:
        raise RuntimeError("Inconsistent CPU capabilities")
    # Validate both memoized and uncached native paths, including rejection parity.
    parity_count=differential({f"{name}:{reuse}":lambda x,lib=lib,reuse=reuse:
        reference_checked(lib,x,reuse=reuse) for name,lib in libs.items() for reuse in (True,False)})
    check_workspace=FfiWorkspace(libs["asm"],capacity=MAX_INPUT)
    try:
        count=differential({**backends,
            "cppAsmLegacyCopy":lambda x:legacy_copy(libs["asm"],x),
            "cppAsmWorkspace":check_workspace.canonicalize})
    finally:
        check_workspace.close()
    checks={name:boundary(lib) for name,lib in libs.items()}
    reports=[benchmark(backends,*w,args.repeats,asm=libs['asm']) for w in WORKLOADS]
    print(json.dumps({"schema":"APNC1-FFI-3","observation":"SYNTHETIC",
        "sourceSha":args.source_sha,"environment":platform.platform(),"pythonVersion":platform.python_version(),
        "librarySha256":{k:getattr(args,k+"_sha256") for k in libs},
        "initialLoadIncludingDigestNs":load_ns,"differentialCasesPerBackend":count,
        "boundaryChecks":checks,"referenceParityCasesPerMode":parity_count,"adaptiveCapabilityMasks":capabilities,"reports":reports,"hostSpeedup":None,"productionEnabled":False,
        "bufferVariants":"same library; fresh full-capacity raw copy, fresh exact copy, or fixed-capacity workspace wiped per call"},
        sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
