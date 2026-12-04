"""Pure immutable read planning. No connector calls or authorization grants."""
from collections import OrderedDict
import hashlib
from autopilot.bootstrap import immutable_read_key
from autopilot.repo_map import _excluded


def _scope(value):
    if not isinstance(value,str) or not value.strip() or len(value)>256 or not value.isprintable():
        raise ValueError("Explicit authorization scope required")
    return value


def plan_reads(requests, *, authorized, scope_id, max_batch=20):
    """Deduplicate only complete immutable file requests, preserving order."""
    if authorized is not True:
        raise PermissionError("Read planning not authorized")
    _scope(scope_id)
    if type(max_batch) is not int or not 1<=max_batch<=100:
        raise ValueError("Invalid batch size")
    if not isinstance(requests,(list,tuple)):
        raise ValueError("Explicit read requests required")
    unique, positions = [], {}
    for request in requests:
        if not isinstance(request,dict) or set(request)!={"repository","commit","path"}:
            raise ValueError("Only immutable file requests may be grouped")
        key = immutable_read_key(request["repository"],request["commit"],request["path"])
        if _excluded(key[2]):
            raise PermissionError("Excluded path")
        if key not in positions:
            positions[key] = len(unique)
            unique.append(key)
    return {"batches":[unique[i:i+max_batch] for i in range(0,len(unique),max_batch)],
            "requested":len(requests),"unique":len(unique),
            "deduplicated":len(requests)-len(unique)}
