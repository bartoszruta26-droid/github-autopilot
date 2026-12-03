"""Lossless artifact transfer contract; caller performs authorized GitHub I/O.

Only exact accessible bytes qualify. A provider URL, generated preview or job
ID is not a file. No download, storage service, execution or host API here.
"""
import base64
import binascii
import hashlib
import re
from urllib.parse import quote
from autopilot.concurrency import session_state_key
from autopilot.operation_guard import preflight
from autopilot.run_reporting import _label, _sha

MAX_INLINE_BYTES = 1024 * 1024
MAX_STREAM_BYTES = 64 * 1024 * 1024
_PATH_PART = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
_FIELDS = {"repository","branch","head","path","producer","artifactId",
           "size","sha256","blobSha","operationKey"}


def _path(path):
    if (not isinstance(path, str) or len(path) > 1024 or
            not all(_PATH_PART.fullmatch(x) and not x.endswith(".")
                    for x in path.split("/"))):
        raise ValueError("Unsafe artifact path")
    return path


def _hashes(data):
    return (hashlib.sha256(data).hexdigest(),
            hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest())


def _intent(intent, *, max_bytes=MAX_INLINE_BYTES):
    if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_STREAM_BYTES:
        raise ValueError("Invalid transfer budget")
    if not isinstance(intent, dict) or set(intent) != _FIELDS:
        raise ValueError("Invalid artifact intent")
    session_state_key(intent["repository"], intent["branch"], "artifact-transfer")
    _path(intent["path"])
    if (not _sha(intent["head"]) or not _sha(intent["blobSha"]) or
            not isinstance(intent["sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", intent["sha256"])
            or type(intent["size"]) is not int or not 1 <= intent["size"] <= max_bytes
            or not all(_label(intent[k]) for k in ("producer","artifactId","operationKey"))):
        raise ValueError("Invalid artifact identity or integrity")


def prepare_transfer(data, *, repository, branch, head, path, allowed_roots,
                     producer, artifact_id, operation_key, authorized,
                     rules_reviewed, max_bytes=MAX_INLINE_BYTES):
    """Prepare a stable intent and exact base64, not a completion receipt.

    The caller must attest source permissions, privacy, license, safe content
    and actual format before use. Budget limit is deliberately conservative.
    """
    if authorized is not True:
        raise PermissionError("Artifact destination not authorized")
    if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_INLINE_BYTES:
        raise ValueError("Invalid transfer limit")
    if not isinstance(data, bytes) or not 1 <= len(data) <= max_bytes:
        raise ValueError("Exact nonempty accessible bytes within budget required")
    _path(path)
    if not isinstance(allowed_roots, (tuple,list)) or not allowed_roots:
        raise ValueError("Explicit destination scope required")
    for root in allowed_roots:
        _path(root)
    scope = preflight(repository=repository, branch=branch, planned_head=head,
                      observed_head=head, authorized=authorized, mode="ACT",
                      allowed_paths=allowed_roots, changed_paths=[path],
                      rules_reviewed=rules_reviewed)
    if not scope["ready"]:
        raise PermissionError("Artifact path or project rules not authorized")
    sha256, blob = _hashes(data)
    intent = dict(repository=repository, branch=branch, head=head,path=path,
                  producer=producer,artifactId=artifact_id,operationKey=operation_key,
                  size=len(data),sha256=sha256,blobSha=blob)
    _intent(intent)
    return dict(intent=intent, contentBase64=base64.b64encode(data).decode("ascii"))


def transfer_decision(intent, *, observed_head, existing_blob_sha,
                      existence_confirmed, authorized, atomic_guard, max_bytes=MAX_INLINE_BYTES):
    """Only new paths or exact existing bytes; never overwrite a conflict."""
    _intent(intent, max_bytes=max_bytes)
    if any(type(x) is not bool for x in (existence_confirmed,authorized,atomic_guard)):
        raise ValueError("Explicit observations required")
    if any(x is not None and not _sha(x) for x in (observed_head,existing_blob_sha)):
        raise ValueError("Invalid remote SHA")
    if not authorized:
        return "BLOCKED"
    if observed_head is None:
        return "OBSERVE_HEAD"
    if not existence_confirmed:
        return "RECONCILE_EFFECT"
    if existing_blob_sha == intent["blobSha"]:
        return "VERIFY_EXISTING"
    if observed_head != intent["head"]:
        return "RECONCILE_HEAD"
    if existing_blob_sha is not None:
        return "PATH_CONFLICT"
    return "CAS_WRITE" if atomic_guard else "ISOLATE_OR_BLOCK"


def verify_transfer(intent, *, commit_sha, observed_head, remote_blob_sha,
                    remote_base64, authenticated, ancestry_verified, diff_in_scope,
                    git_lfs_pointer=False):
    """Validate independent path readback at the exact observed commit.

    The caller checks actual path/ref, parent/ancestry and full diff. A Git
    blob hash alone is not proof of path reachability or matching SHA-256.
    """
    _intent(intent)
    if authenticated is not True:
        raise PermissionError("Artifact readback not authenticated")
    if any(type(v) is not bool for v in (ancestry_verified,diff_in_scope,git_lfs_pointer)):
        raise ValueError("Explicit verification observations required")
    if (not _sha(commit_sha) or observed_head != commit_sha or
            remote_blob_sha != intent["blobSha"] or not ancestry_verified
            or not diff_in_scope or git_lfs_pointer):
        raise ValueError("Artifact commit, scope or blob not verified")
    if not isinstance(remote_base64,str) or len(remote_base64)>2*MAX_INLINE_BYTES:
        raise ValueError("Missing or oversized base64 readback")
    # GitHub can wrap base64 in CR/LF; do not strip arbitrary characters.
    encoded=remote_base64.replace("\r","").replace("\n","")
    if len(encoded)!=4*((intent["size"]+2)//3):
        raise ValueError("Encoded artifact length mismatch")
    try:
        data=base64.b64decode(encoded,validate=True)
    except (ValueError,binascii.Error) as exc:
        raise ValueError("Invalid remote base64") from exc
    if base64.b64encode(data).decode("ascii")!=encoded:
        raise ValueError("Noncanonical remote base64")
    if len(data)!=intent["size"] or _hashes(data)!=(intent["sha256"],intent["blobSha"]):
        raise ValueError("Remote content mismatch")
    link="https://github.com/"+intent["repository"]+"/blob/"+commit_sha+"/"+quote(intent["path"],safe="/")
    return dict(verified=True,commit=commit_sha,path=intent["path"],size=len(data),
                sha256=intent["sha256"],blobSha=intent["blobSha"],url=link)
