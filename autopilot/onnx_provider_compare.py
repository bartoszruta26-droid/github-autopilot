"""AP-118 bounded synthetic MatMul/Relu provider experiment.

No external weights, model downloads, user data or runtime installation.
Host-array run() times include input/output transfer, not device-only latency.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import tempfile
import time

from autopilot.native_compare import summarize
from autopilot.audio_bwe import _read_regular
from autopilot.onnx_provider_evidence import assess_placement, read_provider_assessment, CPU, ACCELERATOR_CANDIDATES, MAX_PROFILE_BYTES

SIZES=(32,128,512)
REQUESTS=(CPU,"CUDAExecutionProvider","QNNExecutionProvider","NnapiExecutionProvider")

def fixture(n):
    if type(n) is not int or n not in SIZES:
        raise ValueError("Unsupported fixture size")
    import numpy as np
    import onnx
    from onnx import helper, TensorProto
    # Original generated graph and deterministic bounded integer-valued floats.
    shape=[n,n]
    graph=helper.make_graph([
        helper.make_node("MatMul",["a","b"],["product"],name="fixture_matmul"),
        helper.make_node("Relu",["product"],["y"],name="fixture_relu")],
        "autopilot_synthetic_matmul_relu",
        [helper.make_tensor_value_info(x,TensorProto.FLOAT,shape) for x in ("a","b")],
        [helper.make_tensor_value_info("y",TensorProto.FLOAT,shape)])
    model=helper.make_model(graph,producer_name="autopilot-synthetic-fixture",
                            opset_imports=[helper.make_opsetid("",13)],ir_version=8)
    onnx.checker.check_model(model)
    raw=model.SerializeToString(deterministic=True)
    a=(np.arange(n*n,dtype=np.int32).reshape(n,n)%17-8).astype(np.float32)
    b=(np.arange(n*n,dtype=np.int32).reshape(n,n)%13-6).astype(np.float32)
    expected=np.maximum(a@b,0)
    return raw,{"a":a,"b":b},expected

def checked_run(session, inputs, expected):
    import numpy as np
    result=session.run(["y"],inputs)
    if (len(result)!=1 or not isinstance(result[0],np.ndarray)
            or result[0].dtype!=np.float32 or result[0].shape!=expected.shape
            or not np.isfinite(result[0]).all()
            or not np.allclose(result[0],expected,rtol=1e-5,atol=1e-4)):
        raise RuntimeError("Synthetic numerical parity failure")
    return result[0]

def session(raw, provider, threads, profile_prefix=None):
    import onnxruntime as ort
    options=ort.SessionOptions()
    options.intra_op_num_threads=threads
    options.inter_op_num_threads=1
    options.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
    options.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED
    if profile_prefix is not None:
        options.enable_profiling=True
        options.profile_file_prefix=str(profile_prefix)
    providers=[CPU] if provider==CPU else [provider,CPU]
    start=time.perf_counter_ns()
    s=ort.InferenceSession(raw,sess_options=options,providers=providers)
    init=time.perf_counter_ns()-start
    s.disable_fallback()
    return s,init

def _duplicate_profile_keys(path):
    """Report only bounded key paths from this original synthetic trace."""
    class Pairs(list):
        pass
    raw=_read_regular(path,MAX_PROFILE_BYTES)
    obj=json.loads(raw,object_pairs_hook=Pairs)
    duplicates=[]
    def visit(value, prefix, depth=0):
        if depth>32 or len(duplicates)>=16:
            return
        if isinstance(value,Pairs):
            seen=set()
            for key,child in value:
                label=key if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}",key) else "<other>"
                current=prefix+"."+label
                if key in seen and len(duplicates)<16:
                    duplicates.append(current)
                seen.add(key)
                visit(child,current,depth+1)
        elif isinstance(value,list):
            for child in value:
                visit(child,prefix+"[]",depth+1)
                if len(duplicates)>=16:
                    break
    visit(obj,"$")
    return sorted(set(duplicates))


def probe(provider,n,threads,repeats):
    if (not isinstance(provider,str) or provider not in ACCELERATOR_CANDIDATES|{CPU}
            or type(n) is not int or n not in SIZES or type(threads) is not int
            or threads not in (1,2,4) or type(repeats) is not int or not 11<=repeats<=31):
        raise ValueError("Invalid bounded experiment request")
    import onnxruntime as ort
    available=ort.get_available_providers()
    raw,inputs,expected=fixture(n)
    base={"provider":provider,"size":n,"threads":threads,
          "modelSha256":hashlib.sha256(raw).hexdigest(),"modelBytes":len(raw),
          "modelOrigin":"original synthetic graph, no third-party weights",
          "opset":13,"inputBytes":sum(x.nbytes for x in inputs.values()),
          "outputBytes":expected.nbytes,"runtimeVersion":ort.__version__,
          "energyJoules":None,"temperatureC":None,"hostSpeedup":None,
          "deviceTransferNs":None,"productionEnabled":False}
    if provider not in available:
        base.update(assess_placement(provider,available,[],[]))
        return base
    with tempfile.TemporaryDirectory(prefix="ap-ort-") as tmp:
        s,profile_init=session(raw,provider,threads,Path(tmp)/"profile")
        try:
            checked_run(s,inputs,expected)
            active=s.get_providers()
        finally:
            profile=Path(s.end_profiling())
        if profile.parent.resolve()!=Path(tmp).resolve():
            raise RuntimeError("Invalid profile artifact location")
        try:
            placement=read_provider_assessment(profile,requested=provider,available=available,active=active)
        except ValueError as exc:
            if str(exc)=="Duplicate profile key":
                raise ValueError("Synthetic trace duplicate key paths: "+repr(_duplicate_profile_keys(profile))) from exc
            raise
        base.update(placement)
        base.update({"profileSessionInitNs":profile_init,"profileNumericalParity":True})
        if placement["status"]!="EXECUTED_REQUESTED":
            return base
        del s
        timed,init=session(raw,provider,threads)
        if timed.get_providers()!=active:
            raise RuntimeError("Timed session provider mismatch")
        for _ in range(3):
            checked_run(timed,inputs,expected)
        samples=[]
        for _ in range(repeats):
            start=time.perf_counter_ns()
            result=timed.run(["y"],inputs)
            ns=time.perf_counter_ns()-start
            # Verify timed outputs, but exclude oracle comparison from run latency.
            import numpy as np
            if (ns<=0 or len(result)!=1 or result[0].dtype!=np.float32
                    or result[0].shape!=expected.shape or not np.isfinite(result[0]).all()
                    or not np.allclose(result[0],expected,rtol=1e-5,atol=1e-4)):
                raise RuntimeError("Timed output mismatch")
            samples.append(ns)
        base.update({"sessionInitNs":init,"warmupCalls":3,"timings":summarize(samples),
                     "timedNumericalParity":True,"timedNodePlacementReprofiled":False,
                     "timingScope":"host array input to host output; transfer included, not separated"})
        return base

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha",required=True)
    parser.add_argument("--provider",action="append",choices=sorted(ACCELERATOR_CANDIDATES|{CPU}))
    parser.add_argument("--repeats",type=int,default=11)
    args=parser.parse_args()
    if len(args.source_sha)!=40 or any(c not in "0123456789abcdef" for c in args.source_sha):
        raise ValueError("Exact source SHA required")
    if not 11<=args.repeats<=31:
        raise ValueError("Invalid sample budget")
    import onnxruntime as ort
    import onnx
    import numpy as np
    affinity=(len(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else os.cpu_count()) or 1
    threads=[t for t in (1,2,4) if t<=(affinity or 1)]
    requested=list(dict.fromkeys(args.provider or REQUESTS))
    if CPU not in requested:
        requested.insert(0,CPU)
    reports=[]
    for provider in requested:
        for n in SIZES:
            for t in threads:
                reports.append(probe(provider,n,t,args.repeats))
    report={"schema":"AP-ONNX-PROVIDER-1","observation":"SYNTHETIC",
            "sourceSha":args.source_sha,"environment":platform.platform(),
            "architecture":platform.machine(),"runtimeVersion":ort.__version__,
            "onnxVersion":onnx.__version__,"numpyVersion":np.__version__,
            "availableProviders":ort.get_available_providers(),"affinityCpuCount":affinity,
            "reports":reports,"productionEnabled":False,"hostSpeedup":None}
    print(json.dumps(report,sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
