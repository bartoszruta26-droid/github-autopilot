"""APNC1 experimental reference kernel; no authorization, I/O or host execution."""
from autopilot.bootstrap import immutable_read_key

MAGIC=b"APNC1\n"
MAX_INPUT=1024*1024
MAX_ROWS=10000


def canonicalize_frame(frame):
    """Uncached contract oracle, retained for independent comparison."""
    return _canonicalize_frame(frame,reuse_validation=False)


def canonicalize_frame_memoized(frame):
    """Equal-function Python alternative, with per-call exact byte reuse."""
    return _canonicalize_frame(frame,reuse_validation=True)


def _canonicalize_frame(frame, *, reuse_validation):
    """Return canonical stable unique identity records or raise ValueError.

    This restricted wire format is not a full read-plan or an authorization
    contract. Callers must independently enforce all resource scope gates.
    """
    if type(frame) is not bytes or len(frame)>MAX_INPUT or not frame.startswith(MAGIC):
        raise ValueError("Invalid APNC1 frame")
    body=frame[len(MAGIC):]
    if body and not body.endswith(b"\n"):
        raise ValueError("Incomplete APNC1 record")
    if body.count(b"\n")>MAX_ROWS:
        raise ValueError("APNC1 row limit")
    result=bytearray(MAGIC)
    seen=set()
    validated=set()
    for line in body.split(b"\n")[:-1]:
        # A byte-identical record already passed all immutable checks in this
        # invocation. The canonical output was emitted (or deduplicated) then.
        if reuse_validation and line in validated:
            continue
        fields=line.split(b"\t")
        if len(fields)!=3:
            raise ValueError("Invalid APNC1 record")
        try:
            repo,sha,path=(x.decode("utf-8",errors="strict") for x in fields)
            key=immutable_read_key(repo,sha,path)
        except (UnicodeError,ValueError) as exc:
            raise ValueError("Invalid APNC1 identity") from exc
        if reuse_validation:
            validated.add(line)
        if key not in seen:
            seen.add(key)
            result.extend("\t".join(key).encode("utf-8")+b"\n")
    return bytes(result)


def encode_identities(records):
    """Build a bounded APNC1 request from explicit immutable identity triples.

    This codec does not check authorization or fetch any repository data.
    Original repository case and record order are preserved on the wire.
    """
    frame=bytearray(MAGIC)
    for count,row in enumerate(records,1):
        if count>MAX_ROWS:
            raise ValueError("APNC1 row limit")
        if type(row) not in (tuple,list) or len(row)!=3 or any(type(v) is not str for v in row):
            raise ValueError("Invalid APNC1 identity triple")
        if sum(map(len,row))+3>MAX_INPUT-len(frame):
            raise ValueError("APNC1 input limit")
        immutable_read_key(*row)
        try:
            line=("\t".join(row)+"\n").encode("utf-8",errors="strict")
        except UnicodeError as exc:
            raise ValueError("Invalid APNC1 Unicode identity") from exc
        if len(frame)+len(line)>MAX_INPUT:
            raise ValueError("APNC1 input limit")
        frame.extend(line)
    return bytes(frame)


def decode_canonical_identities(frame):
    """Decode only stable, unique, canonical APNC1 output; not an access grant."""
    if canonicalize_frame(frame)!=frame:
        raise ValueError("Noncanonical APNC1 response")
    return tuple(tuple(field.decode("utf-8") for field in line.split(b"\t"))
                 for line in frame[len(MAGIC):].split(b"\n")[:-1])
