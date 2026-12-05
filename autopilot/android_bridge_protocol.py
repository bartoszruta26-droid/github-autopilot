"""Read-only local Bridge v1 wire checks. No transport or authorization is implied."""
import json
import re

MAX_BYTES = 4096
MAX_TIMESTAMP = 9_007_199_254_740_991
IDENTITY = ("protocolVersion", "requestId", "sessionId", "operationKey", "target", "command")
REQUEST_FIELDS = frozenset((*IDENTITY, "issuedAtMs", "expiresAtMs", "arguments"))
RECEIPT_FIELDS = frozenset((*IDENTITY, "completedAtMs", "result"))
COMMANDS = ("health", "capabilities")
ERRORS = ("DENIED", "UNAVAILABLE", "INVALID_REQUEST", "CANCELLED")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Duplicate JSON key")
        value[key] = item
    return value


def _reject_number(_):
    raise ValueError("Non-integer JSON number")


def decode_message(raw):
    """Strict bounded JSON decode; use the relevant validator afterwards."""
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES:
        raise ValueError("Invalid wire length or type")
    try:
        value = json.loads(raw.decode("ascii", errors="strict"), object_pairs_hook=_unique_object,
                           parse_float=_reject_number, parse_constant=_reject_number)
    except (ValueError, RecursionError):
        raise ValueError("Invalid Bridge JSON") from None
    if type(value) is not dict:
        raise ValueError("Expected JSON object")
    pending = [(value, 1)]
    while pending:
        item, depth = pending.pop()
        if type(item) is dict:
            if depth > 2 or any(any(ord(c) >= 127 for c in key) for key in item):
                raise ValueError("Invalid Bridge JSON object")
            pending.extend((child, depth + 1) for child in item.values())
        elif type(item) is str:
            if any(ord(c) >= 127 for c in item):
                raise ValueError("Invalid Bridge JSON string")
        elif type(item) is int:
            if not -(2**63) <= item < 2**63:
                raise ValueError("Invalid Bridge JSON integer")
        else:
            raise ValueError("Invalid Bridge JSON type")
    return value


def _timestamp(value):
    return type(value) is int and 0 <= value <= MAX_TIMESTAMP


def _observed(value):
    return type(value) is int and value >= 0


def valid_request(value, now_ms):
    """Validate shape and relative timing; no command is executed here."""
    if type(value) is not dict or set(value) != REQUEST_FIELDS or not _observed(now_ms):
        return False
    if value["protocolVersion"] != "1.0" or value["target"] != "mobywatel":
        return False
    if not all(type(value[k]) is str and _ID.fullmatch(value[k]) is not None
               for k in ("requestId", "sessionId", "operationKey")):
        return False
    if value["command"] not in COMMANDS or type(value["arguments"]) is not dict or value["arguments"]:
        return False
    start, end = value["issuedAtMs"], value["expiresAtMs"]
    return (_timestamp(start) and _timestamp(end) and start <= now_ms < end
            and 1 <= end - start <= 60_000)


def valid_receipt(value, request, now_ms):
    """Correlation only: the caller still needs authenticated, independent readback."""
    if type(value) is not dict or set(value) != RECEIPT_FIELDS or not _observed(now_ms):
        return False
    completed = value["completedAtMs"]
    if not _timestamp(completed) or completed > now_ms or not valid_request(request, completed):
        return False
    if any(value[key] != request[key] for key in IDENTITY):
        return False
    result = value["result"]
    if type(result) is not dict:
        return False
    if set(result) == {"kind"}:
        return result["kind"] == request["command"]
    return (set(result) == {"kind", "code"} and result["kind"] == "error"
            and result["code"] in ERRORS)


def _encode(value):
    wire = json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode("ascii")
    if len(wire) > MAX_BYTES:
        raise ValueError("Invalid wire length")
    return wire


def encode_request(value, now_ms):
    if not valid_request(value, now_ms):
        raise ValueError("Invalid Bridge request")
    return _encode(value)


def encode_receipt(value, request, now_ms):
    if not valid_receipt(value, request, now_ms):
        raise ValueError("Invalid Bridge receipt")
    return _encode(value)


def valid_live_receipt(value, request, now_ms):
    """Fresh correlation only; never proof of transport authenticity or success."""
    return valid_request(request, now_ms) and valid_receipt(value, request, now_ms)


def valid_local_manifest(value):
    """Recognize static model metadata, never a live capability advertisement."""
    return type(value) is dict and value == {
        "protocolVersion": "1.0", "target": "mobywatel", "profile": "LOCAL_MODEL",
        "transport": "NONE", "capabilities": {"health": "MODEL_ONLY", "capabilities": "MODEL_ONLY"},
    }


def matches_local_manifest(raw):
    """Apply the strict wire parser before comparing static metadata."""
    try:
        return valid_local_manifest(decode_message(raw))
    except ValueError:
        return False
