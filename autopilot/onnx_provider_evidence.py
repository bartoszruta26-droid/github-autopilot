"""Conservative AP-118 placement classification; no runtime installation or dispatch."""
from collections import Counter

CPU="CPUExecutionProvider"
# Provider assignment is not a measurement of device utilization or power.
ACCELERATOR_CANDIDATES=frozenset({"CUDAExecutionProvider","TensorrtExecutionProvider",
    "ROCMExecutionProvider","DmlExecutionProvider","QNNExecutionProvider",
    "NnapiExecutionProvider","CoreMLExecutionProvider","OpenVINOExecutionProvider",
    "WebGpuExecutionProvider","VitisAIExecutionProvider"})

def _providers(values):
    if not isinstance(values,(list,tuple)) or any(not isinstance(x,str) or not x for x in values):
        raise ValueError("Invalid provider list")
    if len(set(values))!=len(values):
        raise ValueError("Duplicate provider")
    return set(values)

def assess_placement(requested, available, active, events):
    if not isinstance(requested,str) or not requested:
        raise ValueError("Invalid requested provider")
    av,ac=_providers(available),_providers(active)
    if not isinstance(events,list) or len(events)>100000:
        raise ValueError("Bounded profiling event list required")
    counts=Counter()
    unknown=0
    for e in events:
        if not isinstance(e,dict):
            raise ValueError("Malformed profiling event")
        if e.get("cat")!="Node" or not str(e.get("name","")).endswith("_kernel_time"):
            continue
        args=e.get("args")
        provider=args.get("provider") if isinstance(args,dict) else None
        if not isinstance(provider,str) or provider not in ac or provider not in av:
            unknown+=1
        else:
            counts[provider]+=1
    if requested not in av:
        status="NOT_RUN"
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
