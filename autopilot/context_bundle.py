"""Exact-byte context packaging with path provenance; no model summarization."""
from autopilot.bootstrap import immutable_read_key
from autopilot.immutable_cache import ImmutableReadCache, git_blob_sha
from autopilot.repo_map import _excluded


def build_context_bundle(plan, observations, *, authorized):
    """Deduplicate byte-identical verified payloads within one selected context.

    The caller independently verifies the selected plan, scope and source
    observations. Byte totals count payload only, not tokens or protocol overhead.
    """
    if type(authorized) is not bool:
        raise ValueError("Explicit current authorization required")
    if not authorized:
        raise PermissionError("Context not authorized")
    if not isinstance(plan,dict) or plan.get("ready") is not True:
        raise ValueError("Ready context plan required")
    if type(plan.get("budgetBytes")) is not int or plan["budgetBytes"] < 0:
        raise ValueError("Invalid context payload budget")
    repo,head,_=immutable_read_key(plan["repository"],plan["head"],"README.md")
    if not isinstance(observations,(list,tuple)):
        raise ValueError("Expected exact source observations")
    selected={}
    for item in plan["selected"]:
        path=item["path"]
        immutable_read_key(repo,head,path)
        immutable_read_key(repo,item["blobSha"],path)
        if path in selected or _excluded(path):
            raise ValueError("Invalid selected path")
        if type(item["size"]) is not int or item["size"]<0 or type(item["required"]) is not bool:
            raise ValueError("Invalid selected metadata")
        selected[path]=item
    found={}
    for row in observations:
        if not isinstance(row,dict) or set(row)!={"repository","head","path","data","complete","regular"}:
            raise ValueError("Invalid context observation")
        actual=immutable_read_key(row["repository"],row["head"],row["path"])
        path=row["path"]
        if actual[:2]!=(repo,head) or path not in selected or path in found:
            raise ValueError("Unexpected or duplicate context source")
        data=row["data"]
        target=selected[path]
        if (row["complete"] is not True or row["regular"] is not True
                or not isinstance(data,bytes) or len(data)!=target["size"]
                or git_blob_sha(data)!=target["blobSha"]):
            raise ValueError("Context source differs from selected blob")
        found[path]=data
    missing=[path for path in selected if path not in found]
    if any(selected[path]["required"] for path in missing):
        return {"ready":False,"payloads":[],"sources":[],"missing":missing,
                "payloadBytes":0,"duplicateBytesRemoved":0}
    payloads, sources, by_digest = [], [], {}
    for path in selected:
        if path not in found:
            continue
        data=found[path]
        digest=selected[path]["blobSha"]
        if digest in by_digest:
            i=by_digest[digest]
            if payloads[i]["data"]!=data:
                raise ValueError("Digest collision in context")
        else:
            i=len(payloads)
            by_digest[digest]=i
            payloads.append({"blobSha":digest,"data":data})
        sources.append({"repository":repo,"head":head,"path":path,
                        "blobSha":digest,"payloadIndex":i})
    used=sum(len(p["data"]) for p in payloads)
    if type(plan["budgetBytes"]) is not int or plan["budgetBytes"]<used:
        raise ValueError("Context payload exceeds declared budget")
    return {"ready":True,"payloads":payloads,"sources":sources,"missing":missing,
            "payloadBytes":used,"duplicateBytesRemoved":sum(map(len,found.values()))-used}


def load_context_bundle(plan, *, cache, fetch, scope_id, authorized):
    """Load one selected immutable context, reading only verified cache misses.

    Fetch is an authorized caller callback (repository, full HEAD, path).
    It returns a complete source observation or None for an observed absence.
    Cache access and blob validation precede reuse; no HEAD, CI, permission,
    or mutable ref observations are cached. This is not a host integration.
    """
    if type(authorized) is not bool:
        raise ValueError("Explicit current authorization required")
    if not authorized:
        raise PermissionError("Context not authorized")
    if not isinstance(cache, ImmutableReadCache) or not callable(fetch):
        raise ValueError("Expected scoped cache and source callback")
    if (not isinstance(plan, dict) or not isinstance(plan.get("selected"), (list, tuple))
            or type(plan.get("budgetBytes")) is not int or plan["budgetBytes"] < 0):
        raise ValueError("Invalid selected context plan")
    # Freeze the validated selection before invoking caller-owned transport.
    # A callback may retain and mutate the original plan; it must not change
    # the admitted identities, required flags or byte budget mid-read.
    from copy import deepcopy
    plan = deepcopy(plan)
    build_context_bundle(plan, [], authorized=True)
    if sum(item["size"] for item in plan["selected"]) > plan["budgetBytes"]:
        raise ValueError("Selected source exceeds declared budget")
    repo, head, _ = immutable_read_key(plan["repository"], plan["head"], "README.md")
    entries = plan["selected"]
    for item in entries:
        cache.get_verified(repo, head, item["path"], expected_blob_sha=item["blobSha"],
                           expected_size=item["size"], scope_id=scope_id,
                           authorized=authorized)
    # Even an empty selection must validate current cache scope.
    cache.stats(scope_id=scope_id, authorized=authorized)
    observations = []
    cache_hits = fetch_calls = 0
    required_missing = False
    deferred = []
    # Check every required source before optional transport calls, even if a
    # caller supplies a reordered plan. Scope was checked for all paths above.
    for item in sorted(entries, key=lambda row: not row["required"]):
        path = item["path"]
        if required_missing and not item["required"]:
            deferred.append(path)
            continue
        # Earlier callbacks may evict or populate any admitted cache entry.
        # Recheck both initial hits and misses against the pinned source identity.
        hit = cache.get_verified(repo, head, path, expected_blob_sha=item["blobSha"],
                                 expected_size=item["size"], scope_id=scope_id,
                                 authorized=authorized)
        if hit is not None:
            cache_hits += 1
            row = {"repository": repo, "head": head, "path": path, "data": hit[1],
                   "complete": True, "regular": True}
        else:
            fetch_calls += 1
            row = fetch(repo, head, path)
            if row is None:
                required_missing = required_missing or item["required"]
                continue
            if (not isinstance(row, dict)
                    or set(row) != {"repository", "head", "path", "data", "complete", "regular"}
                    or immutable_read_key(row["repository"], row["head"], row["path"])
                       != (repo, head, path)
                    or row["complete"] is not True or row["regular"] is not True
                    or not isinstance(row["data"], bytes) or len(row["data"]) != item["size"]
                    or git_blob_sha(row["data"]) != item["blobSha"]):
                raise ValueError("Fetched source differs from selected immutable blob")
            cache.put(repo, head, path, data=row["data"], blob_sha=item["blobSha"],
                      observed_size=item["size"], complete=True, regular=True,
                      scope_id=scope_id, authorized=authorized)
        observations.append(dict(row))
    result = build_context_bundle(plan, observations, authorized=authorized)
    return {**result, "cacheHits": cache_hits, "fetchCalls": fetch_calls,
            "deferredPaths": deferred}
