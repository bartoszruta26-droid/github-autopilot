"""Bounded streaming artifact integrity for a trusted local/binary executor.

No network, no remote mutation, no model-context base64. Caller must obtain
real access, pin permissions and scope, and use an authorized CAS transport.
"""
import hashlib
from contextlib import contextmanager
import tempfile
import threading
import re
import time
from urllib.parse import quote
from autopilot.artifact_transfer import _intent, _path, MAX_STREAM_BYTES
from autopilot.operation_guard import preflight
from autopilot.run_reporting import _sha

CHUNK = 256 * 1024


def _digest(stream, size, maximum, seconds):
    if (type(maximum) is not int or not 1 <= maximum <= MAX_STREAM_BYTES
            or type(size) is not int or not 1 <= size <= maximum
            or type(seconds) is not int or not 1 <= seconds <= 900
            or not callable(getattr(stream, "read", None))):
        raise ValueError("Invalid bounded binary stream")
    deadline = time.monotonic() + seconds
    sha = hashlib.sha256()
    blob = hashlib.sha1(b"blob " + str(size).encode("ascii") + b"\0")
    total = 0
    while True:
        if time.monotonic() >= deadline:
            raise TimeoutError("Artifact stream budget expired")
        requested = min(CHUNK, size-total+1)
        data = stream.read(requested)
        if time.monotonic() >= deadline:
            raise TimeoutError("Artifact stream budget expired")
        if not isinstance(data, bytes) or len(data)>requested:
            raise ValueError("Invalid binary stream read")
        if not data:
            break
        total += len(data)
        if total > size:
            raise ValueError("Artifact stream exceeds expected size")
        sha.update(data)
        blob.update(data)
    if total != size:
        raise ValueError("Artifact stream truncated")
    return sha.hexdigest(), blob.hexdigest()


def prepare_stream(stream, *, expected_size, expected_sha256, repository,
                   branch, head, path, allowed_roots, producer, artifact_id,
                   operation_key, authorized, rules_reviewed,
                   max_bytes=MAX_STREAM_BYTES, budget_seconds=120):
    """Derive exact source intent from independently pinned original bytes.

    Input is consumed once. The trusted executor must retain or re-open the
    identical source and compare the returned blob hash before committing.
    Blocking I/O must have its own timeout; this is a cooperative budget.
    """
    if authorized is not True:
        raise PermissionError("Artifact transfer not authorized")
    if not isinstance(expected_sha256,str) or not re.fullmatch(r"[a-f0-9]{64}",expected_sha256):
        raise ValueError("Pinned source SHA-256 required")
    _path(path)
    if not isinstance(allowed_roots,(list,tuple)) or not allowed_roots:
        raise ValueError("Explicit destination scope required")
    for root in allowed_roots:
        _path(root)
    scope=preflight(repository=repository,branch=branch,planned_head=head,
                    observed_head=head,authorized=True,mode="ACT",
                    allowed_paths=allowed_roots,changed_paths=[path],
                    rules_reviewed=rules_reviewed)
    if not scope["ready"]:
        raise PermissionError("Artifact path or project rules not authorized")
    # Validate all declared metadata before consuming potentially expensive input.
    intent=dict(repository=repository,branch=branch,head=head,path=path,
                producer=producer,artifactId=artifact_id,operationKey=operation_key,
                size=expected_size,sha256=expected_sha256,blobSha="0"*40)
    _intent(intent,max_bytes=max_bytes)
    sha,blob=_digest(stream,expected_size,max_bytes,budget_seconds)
    if sha!=expected_sha256:
        raise ValueError("Source digest mismatch")
    intent["blobSha"]=blob
    return intent


def verify_stream(intent, stream, *, commit_sha, observed_head, remote_blob_sha,
                  authenticated, ancestry_verified, diff_in_scope,
                  git_lfs_pointer=False, max_bytes=MAX_STREAM_BYTES,
                  budget_seconds=120):
    """Read the entire exact committed object; a pointer is not its payload."""
    _intent(intent,max_bytes=max_bytes)
    if authenticated is not True:
        raise PermissionError("Readback not authenticated")
    if any(type(v) is not bool for v in (ancestry_verified,diff_in_scope,git_lfs_pointer)):
        raise ValueError("Explicit verification observations required")
    if (not _sha(commit_sha) or observed_head!=commit_sha
            or remote_blob_sha!=intent["blobSha"] or not ancestry_verified
            or not diff_in_scope or git_lfs_pointer):
        raise ValueError("Commit, scope or blob not independently verified")
    if _digest(stream,intent["size"],max_bytes,budget_seconds)!=(intent["sha256"],intent["blobSha"]):
        raise ValueError("Committed bytes mismatch")
    return dict(verified=True,commit=commit_sha,path=intent["path"],size=intent["size"],
                sha256=intent["sha256"],blobSha=intent["blobSha"],
                url="https://github.com/"+intent["repository"]+"/blob/"+commit_sha+"/"+quote(intent["path"],safe="/"))


class _SpoolingReader:
    """Copy bounded chunks while the existing source contract verifies them."""
    def __init__(self, source, spool, size):
        self.source = source
        self.spool = spool
        self.size = size
        self.total = 0

    def read(self, n):
        block = self.source.read(n)
        if not isinstance(block, bytes) or len(block) > n or self.total+len(block) > self.size:
            raise ValueError("Invalid bounded source read")
        if self.spool.write(block) != len(block):
            raise OSError("Incomplete retained artifact write")
        self.total += len(block)
        return block


class _ReadOnlyArtifact:
    def __init__(self, spool):
        self._spool = spool
        self._closed = False

    def read(self, n):
        if self._closed:
            raise ValueError("Artifact read scope ended")
        if type(n) is not int or not 1 <= n <= CHUNK:
            raise ValueError("Use bounded positive artifact reads")
        return self._spool.read(n)


class _RetainedArtifact:
    """Private, synchronous, process-local snapshot; not a persistent store."""
    def __init__(self, spool, intent, maximum, seconds):
        self._spool = spool
        self._intent = dict(intent)
        self._maximum = maximum
        self._seconds = seconds
        self._lock = threading.Lock()
        self._closed = False

    @property
    def intent(self):
        return dict(self._intent)

    @contextmanager
    def open_verified(self):
        """Rehash exact retained bytes, then expose a bounded reader.

        The trusted process must finish its synchronous upload within this
        scope. The caller still checks the returned blob and remote readback.
        """
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("Retained artifact already in use")
        reader = None
        try:
            if self._closed:
                raise ValueError("Retained artifact closed")
            self._spool.seek(0)
            if _digest(self._spool, self._intent["size"], self._maximum, self._seconds) != (
                    self._intent["sha256"], self._intent["blobSha"]):
                raise ValueError("Retained artifact integrity mismatch")
            self._spool.seek(0)
            reader = _ReadOnlyArtifact(self._spool)
            yield reader
        finally:
            if reader is not None:
                reader._closed = True
            self._lock.release()


@contextmanager
def retained_stream(stream, *, expected_size, expected_sha256,
                    max_bytes=MAX_STREAM_BYTES, budget_seconds=120, **metadata):
    """Consume source once into a private temporary file and verify intent.

    Only for an authorized trusted local executor. TemporaryFile is closed
    on all exits; no path, permanent storage, network or resume guarantee.
    Metadata and scope are checked by prepare_stream before reading source.
    """
    if not callable(getattr(stream, "read", None)):
        raise ValueError("Expected binary source")
    with tempfile.TemporaryFile(mode="w+b") as spool:
        tee = _SpoolingReader(stream, spool, expected_size)
        intent = prepare_stream(tee, expected_size=expected_size,
                                expected_sha256=expected_sha256,
                                max_bytes=max_bytes, budget_seconds=budget_seconds,
                                **metadata)
        spool.flush()
        retained = _RetainedArtifact(spool, intent, max_bytes, budget_seconds)
        try:
            yield retained
        finally:
            retained._closed = True
