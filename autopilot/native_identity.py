"""APNC1 experimental reference kernel; no authorization, I/O or host execution."""
from autopilot.bootstrap import immutable_read_key

MAGIC=b"APNC1\n"
MAX_INPUT=1024*1024
MAX_ROWS=10000


def canonicalize_frame(frame):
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
    for line in body.split(b"\n")[:-1]:
        fields=line.split(b"\t")
        if len(fields)!=3:
            raise ValueError("Invalid APNC1 record")
        try:
            repo,sha,path=(x.decode("utf-8",errors="strict") for x in fields)
            key=immutable_read_key(repo,sha,path)
        except (UnicodeError,ValueError) as exc:
            raise ValueError("Invalid APNC1 identity") from exc
        if key not in seen:
            seen.add(key)
            result.extend("\t".join(key).encode("utf-8")+b"\n")
    return bytes(result)
