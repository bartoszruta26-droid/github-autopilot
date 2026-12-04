"""Synthetic local replay key helper; no authentication or production dispatch."""
import hashlib
import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")


def local_replay_digest(principal_id, session_id, operation_key):
    """Return the scoped fixture digest, never an authorization or receipt."""
    ids = (principal_id, session_id, operation_key)
    if not all(type(value) is str and _ID.fullmatch(value) for value in ids):
        return None
    message = "bridge-local-replay-v1:" + ":".join(ids)
    return hashlib.sha256(message.encode("ascii")).hexdigest()
