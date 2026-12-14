"""Bounded immutable read plan; not an actual host batch invocation."""
from itertools import chain
from autopilot.bootstrap import immutable_read_key
from autopilot.repo_map import _excluded

_FIELDS={"requestId","repository","head","path","blobSha","size","required"}


def plan_reads(requests, *, max_reads, max_bytes, authorized, cache=None, scope_id=None):
    return _plan_reads(requests,max_reads=max_reads,max_bytes=max_bytes,
                       authorized=authorized,cache=cache,scope_id=scope_id,
                       reuse_validation=True)


def _plan_reads(requests, *, max_reads, max_bytes, authorized, cache=None,
                scope_id=None, reuse_validation=True):
    """Deduplicate identical immutable requests without dropping required reads."""
    if type(authorized) is not bool:
        raise ValueError("Explicit authorization observation required")
    if not authorized:
        raise PermissionError("Read plan not authorized")
    if type(max_reads) is not int or max_reads<0 or type(max_bytes) is not int or max_bytes<0:
        raise ValueError("Invalid read budget")
    if not isinstance(requests,(list,tuple)):
        raise ValueError("Expected read request list")
    if cache is not None:
        cache.stats(scope_id=scope_id,authorized=authorized)
    grouped,ids={},set()
    validated={}
    if type(reuse_validation) is not bool:
        raise ValueError("Invalid local validation mode")
    for row in requests:
        if not isinstance(row,dict) or set(row)!=_FIELDS:
            raise ValueError("Invalid read request fields")
        identity=(row["repository"],row["head"],row["path"],row["blobSha"])
        # Only exact built-in strings can reuse a previously validated tuple.
        # No authorization, mutable state, request IDs or sizes are memoized.
        memoizable=reuse_validation and all(type(value) is str for value in identity)
        key=validated.get(identity) if memoizable else None
        if key is None:
            key=immutable_read_key(row["repository"],row["head"],row["path"])
            immutable_read_key(row["repository"],row["blobSha"],row["path"])
            if _excluded(row["path"]):
                raise PermissionError("Excluded source path")
            if memoizable:
                validated[identity]=key
        request=row["requestId"]
        if not isinstance(request,str) or not request.strip() or request in ids:
            raise ValueError("Invalid or duplicate request ID")
        ids.add(request)
        if type(row["size"]) is not int or row["size"]<0 or type(row["required"]) is not bool:
            raise ValueError("Explicit observed size and requirement required")
        if key in grouped:
            item=grouped[key]
            if (item["blobSha"],item["size"])!=(row["blobSha"],row["size"]):
                raise ValueError("Conflicting immutable read identity")
            item["requestIds"].append(request)
            item["required"]|=row["required"]
        else:
            grouped[key]={**{k:row[k] for k in ("head","path","blobSha","size","required")},
                          "repository":key[0],"requestIds":[request]}
    hits, required, optional = [], [], []
    required_bytes = 0
    for item in grouped.values():
        cached = None
        if cache is not None:
            cached=cache.get_verified(item["repository"],item["head"],item["path"],
                                      expected_blob_sha=item["blobSha"],expected_size=item["size"],
                                      scope_id=scope_id,authorized=authorized)
        if cached is not None:
            hits.append(item)
        elif item["required"]:
            required.append(item)
            required_bytes += item["size"]
        else:
            optional.append(item)
    if len(required)>max_reads or required_bytes>max_bytes:
        return {"ready":False,"reads":[],"deferred":list(grouped.values()),"plannedBytes":0,"cacheHits":[]}
    chosen, deferred, used=[],[],0
    for item in chain(required, optional):
        if len(chosen)<max_reads and used+item["size"]<=max_bytes:
            chosen.append(item)
            used+=item["size"]
        else:
            deferred.append(item)
    return {"ready":True,"reads":chosen,"deferred":deferred,"plannedBytes":used,"cacheHits":hits}

def reconcile_reads(plan, observations, *, cache=None, scope_id=None, authorized=False):
    """Match complete remote read observations exactly to the selected plan.

    Data is validated by Git blob identity; evidence and transport authenticity
    are externally established. The result is a receipt summary, not execution.
    """
    from autopilot.immutable_cache import git_blob_sha
    if type(authorized) is not bool:
        raise ValueError("Explicit current authorization required")
    if not authorized:
        raise PermissionError("Read reconciliation not authorized")
    if not isinstance(plan,dict) or plan.get("ready") is not True:
        raise ValueError("Ready read plan required")
    if not isinstance(observations,(list,tuple)):
        raise ValueError("Expected read observations")
    if cache is not None:
        cache.stats(scope_id=scope_id,authorized=authorized)
    keys, request_ids = set(), set()
    expected = {}
    for category in ("reads","cacheHits","deferred"):
        rows=plan.get(category)
        if not isinstance(rows,list):
            raise ValueError("Invalid read plan category")
        for item in rows:
            key=immutable_read_key(item["repository"],item["head"],item["path"])
            immutable_read_key(item["repository"],item["blobSha"],item["path"])
            ids=item["requestIds"]
            if (key in keys or _excluded(key[2]) or type(item["size"]) is not int
                    or item["size"]<0 or type(item["required"]) is not bool
                    or not isinstance(ids,list) or not ids
                    or any(not isinstance(i,str) or not i.strip() for i in ids)
                    or len(ids)!=len(set(ids)) or request_ids.intersection(ids)):
                raise ValueError("Invalid or duplicate planned identity")
            if category=="deferred" and item["required"]:
                raise ValueError("Required source cannot be deferred in a ready plan")
            keys.add(key)
            request_ids.update(ids)
            if category == "reads":
                expected[key] = item
    if type(plan.get("plannedBytes")) is not int or plan["plannedBytes"]!=sum(x["size"] for x in plan["reads"]):
        raise ValueError("Inconsistent planned byte budget")
    seen,receipts,verified=set(),set(),[]
    for item in observations:
        if not isinstance(item,dict) or set(item)!={"repository","head","path","data","complete","regular","evidenceRef"}:
            raise ValueError("Invalid read observation")
        key=immutable_read_key(item["repository"],item["head"],item["path"])
        if key not in expected or key in seen:
            raise ValueError("Unexpected or duplicate read observation")
        ref=item["evidenceRef"]
        if not isinstance(ref,str) or not ref.strip() or ref in receipts:
            raise ValueError("Duplicate or missing evidence reference")
        receipts.add(ref)
        seen.add(key)
        planned=expected[key]
        if (item["complete"] is not True or item["regular"] is not True
                or not isinstance(item["data"],bytes)
                or len(item["data"])!=planned["size"]
                or git_blob_sha(item["data"])!=planned["blobSha"]):
            raise ValueError("Read result differs from immutable plan")
        verified.extend(planned["requestIds"])
    missing=[expected[k]["path"] for k in sorted(set(expected)-seen)]
    for item in plan.get("cacheHits",[]):
        hit=None
        if cache is not None:
            hit=cache.get_verified(item["repository"],item["head"],item["path"],
                                   expected_blob_sha=item["blobSha"],expected_size=item["size"],
                                   scope_id=scope_id,authorized=authorized)
        if hit is None:
            missing.append(item["path"])
        else:
            verified.extend(item["requestIds"])
    deferred_ids=sorted(i for item in plan["deferred"] for i in item["requestIds"])
    return {"complete":not missing,"verifiedRequestIds":sorted(verified),
            "missingPaths":missing,"deferredRequestIds":deferred_ids,
            "allRequestedComplete":not missing and not deferred_ids}


def partition_read_plan(plan, *, max_batch=20, authorized=False):
    """Group only selected immutable reads into bounded advisory partitions.

    Reuse the canonical inventory validator; cached or deferred items are
    never added to selected remote work. No dispatch, readback or host batching
    is performed and no provider-call savings are inferred.
    """
    from copy import deepcopy
    if type(authorized) is not bool:
        raise ValueError("Explicit current authorization required")
    if not authorized:
        raise PermissionError("Read partition not authorized")
    if type(max_batch) is not int or not 1<=max_batch<=100:
        raise ValueError("Invalid bounded read partition size")
    # Empty observations validate inventory without claiming any remote effect.
    reconcile_reads(plan,[],authorized=True)
    # A recovered plan may be reordered; mandatory evidence still takes priority.
    # Python sorting is stable within each priority group.
    reads=sorted(plan["reads"], key=lambda item: not item["required"])
    return [deepcopy(reads[i:i+max_batch]) for i in range(0,len(reads),max_batch)]


def execute_read_plan(plan, *, fetch_batch, authorized=False, max_batch=20,
                      cache=None, scope_id=None):
    """Execute selected immutable partitions through an authorized callback.

    The callback receives only a detached selected partition and returns a
    list of observed read receipts. A missing receipt stops further dispatch;
    no retry, mutable ref, host authorization or provider success is inferred.
    Counts describe callback invocations, not network requests or host latency.
    """
    from copy import deepcopy
    from autopilot.immutable_cache import ImmutableReadCache
    if type(authorized) is not bool:
        raise ValueError("Explicit current authorization required")
    if not authorized:
        raise PermissionError("Read execution not authorized")
    if not callable(fetch_batch):
        raise ValueError("Explicit batch reader required")
    if cache is not None and not isinstance(cache, ImmutableReadCache):
        raise ValueError("Expected scoped immutable cache")
    frozen = deepcopy(plan)
    batches = partition_read_plan(frozen, max_batch=max_batch, authorized=True)
    reconcile_reads(frozen, [], cache=cache, scope_id=scope_id, authorized=True)
    # Check every selected and cached path against scope before any callback.
    if cache is not None:
        for item in frozen["reads"] + frozen["cacheHits"]:
            cache.get_verified(item["repository"], item["head"], item["path"],
                expected_blob_sha=item["blobSha"], expected_size=item["size"],
                scope_id=scope_id, authorized=True)
    def check_hits():
        for item in frozen["cacheHits"]:
            if cache is None or cache.get_verified(item["repository"], item["head"],
                    item["path"], expected_blob_sha=item["blobSha"],
                    expected_size=item["size"], scope_id=scope_id, authorized=True) is None:
                raise ValueError("Planned cache hit unavailable; replan before dispatch")
    check_hits()
    observations = []
    evidence_refs = set()
    calls = 0
    for batch in batches:
        # A previous callback may have invalidated the cache.
        if calls:
            check_hits()
        # A caller cannot mutate the admitted partition via its input argument.
        returned = fetch_batch(deepcopy(batch))
        calls += 1
        if not isinstance(returned, (list, tuple)):
            raise ValueError("Expected batch read observations")
        returned = deepcopy(returned)
        local = {"ready": True, "reads": batch, "cacheHits": [], "deferred": [],
                 "plannedBytes": sum(item["size"] for item in batch)}
        receipt = reconcile_reads(local, returned, authorized=True)
        # Each partition is independently validated once. Track evidence
        # identities across partitions without rescanning all previous blobs.
        refs = {row["evidenceRef"] for row in returned}
        if evidence_refs.intersection(refs):
            raise ValueError("Duplicate evidence reference across partitions")
        evidence_refs.update(refs)
        observations.extend(returned)
        if not receipt["complete"]:
            break
    result = reconcile_reads(frozen, observations, cache=cache, scope_id=scope_id,
                             authorized=True)
    # Only independently matched observations can seed the cache. Calculate the
    # receipt before filling it, so LRU eviction cannot erase earlier evidence.
    if cache is not None:
        expected = {immutable_read_key(x["repository"], x["head"], x["path"]): x
                    for x in frozen["reads"]}
        for row in observations:
            key = immutable_read_key(row["repository"], row["head"], row["path"])
            item = expected[key]
            cache.put(*key, data=row["data"], blob_sha=item["blobSha"],
                observed_size=item["size"], complete=True, regular=True,
                scope_id=scope_id, authorized=True)
    return {**result, "batchCalls": calls, "observedReads": len(observations),
            "plannedBatches": len(batches)}
