"""Session-local immutable source cache. No network or authorization service."""
from collections import OrderedDict
import hashlib
from autopilot.bootstrap import immutable_read_key
from autopilot.repo_map import _excluded


def git_blob_sha(data):
    if not isinstance(data, bytes):
        raise ValueError("Exact source bytes required")
    digest = hashlib.sha1(f"blob {len(data)}\0".encode("ascii"))
    digest.update(data)
    return digest.hexdigest()


class ImmutableReadCache:
    """One trusted caller scope; never a cache of mutable refs or permissions."""
    def __init__(self, *, scope_id, max_bytes=1024*1024, max_entries=128,
                 repository=None, prefixes=()):
        if not isinstance(scope_id,str) or not scope_id.strip() or len(scope_id)>1024 or not scope_id.isprintable():
            raise ValueError("Explicit caller scope required")
        if type(max_bytes) is not int or max_bytes<0 or type(max_entries) is not int or max_entries<1:
            raise ValueError("Invalid cache capacity")
        self._scope=scope_id
        self._repository=None if repository is None else immutable_read_key(repository,"a"*40,"README.md")[0]
        if not isinstance(prefixes,(tuple,list)):
            raise ValueError("Invalid cache path scope")
        self._prefixes=tuple(immutable_read_key("local/repo","a"*40,p)[2] for p in prefixes)
        if len(set(self._prefixes))!=len(self._prefixes) or any(_excluded(p) for p in self._prefixes):
            raise ValueError("Duplicate or excluded cache path scope")
        self._max_bytes=max_bytes
        self._max_entries=max_entries
        self._entries=OrderedDict()
        self._bytes=0

    def _key(self, repository, commit_sha, path, scope_id, authorized):
        if type(authorized) is not bool:
            raise ValueError("Explicit current authorization required")
        if not authorized or scope_id!=self._scope:
            raise PermissionError("Cache access outside current scope")
        key=immutable_read_key(repository,commit_sha,path)
        if (_excluded(key[2]) or self._repository is not None and key[0]!=self._repository
                or self._prefixes and not any(key[2]==p or key[2].startswith(p+"/") for p in self._prefixes)):
            raise PermissionError("Excluded or out-of-scope source path")
        return key

    def put(self, repository, commit_sha, path, *, data, blob_sha, observed_size,
            complete, regular, scope_id, authorized):
        key=self._key(repository,commit_sha,path,scope_id,authorized)
        if complete is not True or regular is not True:
            raise ValueError("Complete regular source observation required")
        if type(observed_size) is not int or not isinstance(data,bytes) or observed_size!=len(data):
            raise ValueError("Observed byte size mismatch")
        if git_blob_sha(data)!=blob_sha:
            raise ValueError("Git blob digest mismatch")
        if key in self._entries:
            if self._entries[key]!=(blob_sha,data):
                raise ValueError("Immutable source identity conflict")
            self._entries.move_to_end(key)
            return True
        if len(data)>self._max_bytes:
            return False
        while self._entries and (self._bytes+len(data)>self._max_bytes or len(self._entries)>=self._max_entries):
            _,(_,old)=self._entries.popitem(last=False)
            self._bytes-=len(old)
        self._entries[key]=(blob_sha,data)
        self._bytes+=len(data)
        return True

    def get(self, repository, commit_sha, path, *, scope_id, authorized):
        key=self._key(repository,commit_sha,path,scope_id,authorized)
        entry=self._entries.get(key)
        if entry is not None:
            self._entries.move_to_end(key)
        return entry

    def clear(self, *, scope_id, authorized):
        if type(authorized) is not bool:
            raise ValueError("Explicit current authorization required")
        if not authorized or scope_id!=self._scope:
            raise PermissionError("Cache access outside current scope")
        self._entries.clear()
        self._bytes=0

    def stats(self, *, scope_id, authorized):
        if type(authorized) is not bool:
            raise ValueError("Explicit current authorization required")
        if not authorized or scope_id!=self._scope:
            raise PermissionError("Cache access outside current scope")
        return {"entries":len(self._entries),"bytes":self._bytes}

    def get_verified(self, repository, commit_sha, path, *, expected_blob_sha,
                     expected_size, scope_id, authorized):
        """Check the cached bytes against a separately observed immutable tree."""
        key=self._key(repository,commit_sha,path,scope_id,authorized)
        immutable_read_key(repository,expected_blob_sha,path)
        if type(expected_size) is not int or expected_size<0:
            raise ValueError("Expected observed tree size")
        entry=self._entries.get(key)
        if entry is None:
            return None
        digest,data=entry
        if digest!=expected_blob_sha or len(data)!=expected_size:
            raise ValueError("Cache does not match observed tree identity")
        self._entries.move_to_end(key)
        return entry
