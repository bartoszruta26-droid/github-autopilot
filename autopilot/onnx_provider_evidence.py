"""AP-118 bounded aggregation of local ONNX profiler observations.

Configured provider and observed node placement are different claims.
A profiler event does not establish accelerator hardware execution.
Only consume trusted local trace files from the authorized run.
"""
import hashlib
import json
import math
import re
from collections import Counter
from autopilot.audio_bwe import _read_regular

MAX_PROFILE_BYTES=4*1024*1024
MAX_EVENTS=50000
_PROVIDER=re.compile(r"[A-Za-z][A-Za-z0-9_]{0,80}ExecutionProvider")
CPU="CPUExecutionProvider"
ACCELERATOR_CANDIDATES=frozenset({"CUDAExecutionProvider","TensorrtExecutionProvider",
    "ROCMExecutionProvider","DmlExecutionProvider","QNNExecutionProvider",
    "NnapiExecutionProvider","CoreMLExecutionProvider","OpenVINOExecutionProvider",
    "WebGpuExecutionProvider","VitisAIExecutionProvider"})


def _bounded_time(value):
    return type(value) in (int,float) and 0<=value<=2**53-1 and math.isfinite(value)


def summarize_placement(events, *, expected_provider):
    if not isinstance(expected_provider,str) or not _PROVIDER.fullmatch(expected_provider):
        raise ValueError("Invalid expected provider")
    if type(events) is not list or not 1<=len(events)<=MAX_EVENTS:
        raise ValueError("Invalid bounded profiler event list")
    counts=Counter()
    for event in events:
        if not isinstance(event,dict):
            raise ValueError("Invalid profiler event")
        name=event.get("name")
        if event.get("cat")!="Node" or not isinstance(name,str) or not name.endswith("_kernel_time"):
            continue
        args=event.get("args")
        dur=event.get("dur")
        if not isinstance(args,dict) or args.get("provider")!=expected_provider:
            raise ValueError("Missing or unexpected node provider")
        if event.get("ph")!="X" or not _bounded_time(event.get("ts")) or not _bounded_time(dur):
            raise ValueError("Incomplete or invalid kernel timing event")
        op_name=args.get("op_name")
        if not isinstance(op_name,str) or not op_name.strip() or len(op_name)>256:
            raise ValueError("Missing or invalid operator identity")
        counts[expected_provider]+=1
    if not counts:
        raise ValueError("No executed kernel placement observed")
    return {"nodeEvents":sum(counts.values()),"providerCounts":dict(counts),
            "placementEvidence":"LOCAL_PROFILE","hardwareAccelerationVerified":False}


def _unique_pairs(pairs):
    out={}
    for key,value in pairs:
        if key in out:
            raise ValueError("Duplicate profile key")
        out[key]=value
    return out


def _invalid_constant(value):
    raise ValueError("Nonfinite profile constant")


def _finite_float(value):
    number=float(value)
    if not math.isfinite(number):
        raise ValueError("Nonfinite profile number")
    return number


def _decode_profile(raw):
    try:
        return json.loads(raw,object_pairs_hook=_unique_pairs,
                          parse_constant=_invalid_constant,parse_float=_finite_float)
    except RecursionError as exc:
        raise ValueError("Excessive profiler JSON nesting") from exc


def read_placement(path, *, expected_provider):
    raw=_read_regular(path,MAX_PROFILE_BYTES)
    return {**summarize_placement(_decode_profile(raw),expected_provider=expected_provider),
            "profileSha256":hashlib.sha256(raw).hexdigest()}


def _providers(values):
    if (not isinstance(values,(list,tuple)) or len(values)>128
            or any(not isinstance(x,str) or not _PROVIDER.fullmatch(x) for x in values)):
        raise ValueError("Invalid bounded provider list")
    if len(set(values))!=len(values):
        raise ValueError("Duplicate provider")
    return set(values)


def assess_placement(requested, available, active, events):
    """Classify local configured/observed providers, never physical hardware."""
    if not isinstance(requested,str) or not _PROVIDER.fullmatch(requested):
        raise ValueError("Invalid requested provider")
    av,ac=_providers(available),_providers(active)
    if not ac<=av:
        raise ValueError("Active provider not in observed available list")
    if type(events) is not list or len(events)>MAX_EVENTS:
        raise ValueError("Invalid bounded profiler event list")
    counts=Counter()
    unknown=0
    for event in events:
        if not isinstance(event,dict):
            raise ValueError("Invalid profiler event")
        name=event.get("name")
        if event.get("cat")!="Node" or not isinstance(name,str) or not name.endswith("_kernel_time"):
            continue
        args=event.get("args")
        provider=args.get("provider") if isinstance(args,dict) else None
        if not isinstance(provider,str) or provider not in ac:
            unknown+=1
            continue
        try:
            # One canonical strict kernel validator; classification must not
            # credit incomplete timing or identity records.
            summarize_placement([event],expected_provider=provider)
        except ValueError:
            unknown+=1
        else:
            counts[provider]+=1
    if requested not in av:
        status="NOT_RUN" if not ac and not events else "PLACEMENT_UNKNOWN"
    elif requested not in ac:
        status="SESSION_FALLBACK" if ac else "PLACEMENT_UNKNOWN"
    elif unknown or not counts:
        status="PLACEMENT_UNKNOWN"
    elif set(counts)=={requested}:
        status="EXECUTED_REQUESTED"
    elif requested in counts:
        status="MIXED_PLACEMENT"
    else:
        status="OTHER_PLACEMENT"
    return {"requestedProvider":requested,"availableProviders":list(available),
            "sessionProviders":list(active),"kernelEventsByProvider":dict(sorted(counts.items())),
            "unattributedKernelEvents":unknown,"status":status,
            "nonCpuProviderPlacementVerified":status=="EXECUTED_REQUESTED" and requested in ACCELERATOR_CANDIDATES,
            "physicalDeviceUtilizationVerified":False,"productionEnabled":False}


def _decode_pinned_runtime_profile(raw):
    """Project the ORT 1.22.1 trace without using auxiliary thread statistics.

    This runtime can repeat numeric or inactive thread identifiers under sub_threads.
    No duplicate evidence field, or duplicate at any other path, is accepted.
    """
    class Pairs(list):
        pass
    try:
        root=json.loads(raw,object_pairs_hook=Pairs,
                        parse_constant=_invalid_constant,parse_float=_finite_float)
        ignored=0
        target=("[]","args","thread_scheduling_stats","sub_threads")

        def convert(value,path,depth=0):
            nonlocal ignored
            if depth>64:
                raise ValueError("Excessive profiler JSON nesting")
            if isinstance(value,Pairs):
                out={}
                if path==target:
                    seen=set()
                    for key,child in value:
                        # libstdc++ streams a default std::thread::id with this
                        # exact sentinel (not a numeric thread identifier).
                        # ORT serializes unused pool entries as auxiliary stats.
                        # https://gcc.gnu.org/onlinedocs/gcc-13.5.0/libstdc%2B%2B/api/a00215_source.html
                        metadata=convert(child,path+("<thread>",),depth+1)
                        if key=="thread::id of a non-executing thread":
                            if (not isinstance(metadata,dict) or
                                    set(metadata)!={"num_run","core"} or
                                    type(metadata["num_run"]) is not int or
                                    type(metadata["core"]) is not int or
                                    metadata["num_run"]!=0 or metadata["core"]!=-1):
                                raise ValueError("Unexpected inactive thread metadata")
                        elif not key.isascii() or not key.isdecimal() or len(key)>32:
                            raise ValueError("Unexpected thread metadata key")
                        if key in seen:
                            ignored+=1
                        seen.add(key)
                    return {}
                for key,child in value:
                    if key in out:
                        raise ValueError("Duplicate profile key")
                    out[key]=convert(child,path+(key,),depth+1)
                return out
            if isinstance(value,list):
                return [convert(child,path+("[]",),depth+1) for child in value]
            return value
        return convert(root,()),ignored
    except RecursionError as exc:
        raise ValueError("Excessive profiler JSON nesting") from exc


def read_provider_assessment(path, *, requested, available, active, runtime_version=None):
    raw=_read_regular(path,MAX_PROFILE_BYTES)
    if runtime_version=="1.22.1":
        events,ignored=_decode_pinned_runtime_profile(raw)
    else:
        events,ignored=_decode_profile(raw),0
    return {**assess_placement(requested,available,active,events),
            "profileSha256":hashlib.sha256(raw).hexdigest(),
            "ignoredRuntimeThreadDuplicateKeys":ignored}
