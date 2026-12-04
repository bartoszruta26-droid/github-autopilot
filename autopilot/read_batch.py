"""Bounded immutable read plan; not an actual host batch invocation."""
from autopilot.bootstrap import immutable_read_key
from autopilot.repo_map import _excluded

_FIELDS={"requestId","repository","head","path","blobSha","size","required"}


def plan_reads(requests, *, max_reads, max_bytes, authorized, cache=None, scope_id=None):
    """Deduplicate identical immutable requests without dropping required reads."""
    if type(authorized) is not bool:
        raise ValueError("Explicit authorization observation required")
    if not authorized:
        raise PermissionError("Read plan not authorized")
    if type(max_reads) is not int or max_reads<0 or type(max_bytes) is not int or max_bytes<0:
        raise ValueError("Invalid read budget")
    if not isinstance(requests,(list,tuple)):
        raise ValueError("Expected read request list")
    grouped,ids={},set()
    for row in requests:
        if not isinstance(row,dict) or set(row)!=_FIELDS:
            raise ValueError("Invalid read request fields")
        key=immutable_read_key(row["repository"],row["head"],row["path"])
        immutable_read_key(row["repository"],row["blobSha"],row["path"])
        request=row["requestId"]
        if not isinstance(request,str) or not request.strip() or request in ids:
            raise ValueError("Invalid or duplicate request ID")
        ids.add(request)
        if type(row["size"]) is not int or row["size"]<0 or type(row["required"]) is not bool:
            raise ValueError("Explicit observed size and requirement required")
        if _excluded(row["path"]):
            raise PermissionError("Excluded source path")
        if key in grouped:
            item=grouped[key]
            if (item["blobSha"],item["size"])!=(row["blobSha"],row["size"]):
                raise ValueError("Conflicting immutable read identity")
            item["requestIds"].append(request)
            item["required"]|=row["required"]
        else:
            grouped[key]={**{k:row[k] for k in ("head","path","blobSha","size","required")},
                          "repository":key[0],"requestIds":[request]}
    hits, pending=[],[]
    for item in grouped.values():
        cached = None
        if cache is not None:
            cached=cache.get_verified(item["repository"],item["head"],item["path"],
                                      expected_blob_sha=item["blobSha"],expected_size=item["size"],
                                      scope_id=scope_id,authorized=authorized)
        (hits if cached is not None else pending).append(item)
    required=[item for item in pending if item["required"]]
    if len(required)>max_reads or sum(item["size"] for item in required)>max_bytes:
        return {"ready":False,"reads":[],"deferred":list(grouped.values()),"plannedBytes":0,"cacheHits":[]}
    chosen, deferred, used=[],[],0
    for item in required+[x for x in pending if not x["required"]]:
        if len(chosen)<max_reads and used+item["size"]<=max_bytes:
            chosen.append(item)
            used+=item["size"]
        else:
            deferred.append(item)
    return {"ready":True,"reads":chosen,"deferred":deferred,"plannedBytes":used,"cacheHits":hits}
