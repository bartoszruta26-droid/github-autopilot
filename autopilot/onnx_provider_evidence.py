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


def read_placement(path, *, expected_provider):
    raw=_read_regular(path,MAX_PROFILE_BYTES)
    try:
        events=json.loads(raw,object_pairs_hook=_unique_pairs,
                          parse_constant=_invalid_constant,parse_float=_finite_float)
    except RecursionError as exc:
        raise ValueError("Excessive profiler JSON nesting") from exc
    return {**summarize_placement(events,expected_provider=expected_provider),
            "profileSha256":hashlib.sha256(raw).hexdigest()}
