"""Pure immutable read planning. No connector calls or authorization grants."""
from collections import OrderedDict
import hashlib
import re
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


def _blob_identity(value):
    if not isinstance(value,str) or not re.fullmatch(r"[a-f0-9]{40}",value):
        raise ValueError("Expected complete Git blob SHA")
    return value


def git_blob_sha(data):
    if not isinstance(data,bytes):
        raise ValueError("Expected complete bytes")
    return hashlib.sha1(("blob %d" % len(data)).encode("ascii")+b"\0"+data).hexdigest()


class ImmutableReadCache:
    """Bounded in-memory cache for a single authorized scope, not persistent."""

    def __init__(self, scope_id, *, max_bytes=8*1024*1024, max_entries=256,
                 repository=None, prefixes=()):
        self.scope_id = _scope(scope_id)
        self.repository = (None if repository is None else
                           immutable_read_key(repository,"a"*40,"README.md")[0])
        if not isinstance(prefixes,(tuple,list)):
            raise ValueError("Invalid cache path scope")
        self.prefixes = tuple(immutable_read_key("local/repo","a"*40,p)[2] for p in prefixes)
        if type(max_bytes) is not int or max_bytes<1 or type(max_entries) is not int or max_entries<1:
            raise ValueError("Invalid cache bounds")
        self.max_bytes, self.max_entries = max_bytes,max_entries
        self._data = OrderedDict()
        self._used = 0

    def _key(self, repository, commit, path, *, authorized, scope_id):
        if authorized is not True or _scope(scope_id)!=self.scope_id:
            raise PermissionError("Cache access outside authorization scope")
        key = immutable_read_key(repository,commit,path)
        if (_excluded(path) or self.repository is not None and key[0]!=self.repository
                or self.prefixes and not any(path==p or path.startswith(p+"/") for p in self.prefixes)):
            raise PermissionError("Excluded or out-of-scope source")
        return key

    def put(self, repository, commit, path, data, *, blob_sha, complete, authorized, scope_id):
        key = self._key(repository,commit,path,authorized=authorized,scope_id=scope_id)
        _blob_identity(blob_sha)
        if complete is not True or git_blob_sha(data)!=blob_sha:
            raise ValueError("Incomplete or mismatched immutable source")
        prior = self._data.get(key)
        if prior is not None and prior != (blob_sha,data):
            raise ValueError("Immutable identity conflict")
        if len(data)>self.max_bytes:
            return False
        if prior is not None:
            self._data.move_to_end(key)
            return True
        while self._data and (self._used+len(data)>self.max_bytes or len(self._data)>=self.max_entries):
            _,(_,old)=self._data.popitem(last=False)
            self._used-=len(old)
        self._data[key]=(blob_sha,data)
        self._used+=len(data)
        return True

    def get(self, repository, commit, path, *, blob_sha, authorized, scope_id):
        key = self._key(repository,commit,path,authorized=authorized,scope_id=scope_id)
        _blob_identity(blob_sha)
        result = self._data.get(key)
        if result is None:
            return None
        if result[0]!=blob_sha:
            raise ValueError("Immutable identity conflict")
        self._data.move_to_end(key)
        return result[1]

    def clear(self):
        self._data.clear()
        self._used=0


def deduplicate_context(sources, *, authorized, scope_id, budget_bytes,
                        required_paths=(), max_paths=1000):
    """Deduplicate verified identical bytes while retaining every path reference.

    This is lossless content grouping, not semantic summarization or token counts.
    Only one repository and immutable commit may contribute to a context.
    """
    if authorized is not True:
        raise PermissionError("Context access not authorized")
    _scope(scope_id)
    if type(budget_bytes) is not int or budget_bytes<0 or not isinstance(sources,(list,tuple)):
        raise ValueError("Invalid context budget or sources")
    if (type(max_paths) is not int or not 1<=max_paths<=10000 or len(sources)>max_paths
            or not isinstance(required_paths,(list,tuple))):
        raise ValueError("Invalid context path budget")
    required={immutable_read_key("local/repo","a"*40,p)[2] for p in required_paths}
    if len(required)!=len(required_paths):
        raise ValueError("Duplicate required context path")
    groups, paths, scope = OrderedDict(),set(),None
    for s in sources:
        if not isinstance(s,dict) or set(s)!={"repository","commit","path","blobSha","data","complete"}:
            raise ValueError("Invalid context source")
        key=immutable_read_key(s["repository"],s["commit"],s["path"])
        if scope is not None and key[:2]!=scope:
            raise ValueError("Mixed source scope")
        scope=key[:2]
        if _excluded(key[2]) or key in paths:
            raise ValueError("Excluded or duplicate context path")
        paths.add(key)
        if s["complete"] is not True or git_blob_sha(s["data"])!=s["blobSha"]:
            raise ValueError("Incomplete context evidence")
        group=groups.setdefault(s["blobSha"],{"blobSha":s["blobSha"],"data":s["data"],"paths":[]})
        if group["data"]!=s["data"]:
            raise ValueError("Conflicting content identity")
        group["paths"].append(key[2])
    if required-{key[2] for key in paths}:
        return {"ready":False,"usedBytes":0,"sources":[],"reason":"MISSING_REQUIRED"}
    used=sum(len(g["data"]) for g in groups.values())
    if used>budget_bytes:
        return {"ready":False,"usedBytes":0,"sources":[],"reason":"REQUIRED_BUDGET"}
    return {"ready":True,"usedBytes":used,"sources":list(groups.values()),"reason":"LOSSLESS_GROUPING"}
