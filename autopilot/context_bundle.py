"""Exact-byte context packaging with path provenance; no model summarization."""
from autopilot.bootstrap import immutable_read_key
from autopilot.immutable_cache import git_blob_sha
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
