"""User-mediated Android assistant handoff, not a live transport."""
import json
import re
from dataclasses import dataclass, field

_ID = re.compile(r"[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}")
_MAX_REQUEST_BYTES = 16 * 1024
_MAX_REPLY_BYTES = 16 * 1024


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _utf16_length(value: str) -> int:
    try:
        return len(value.encode("utf-16-le")) // 2
    except UnicodeError:
        raise ValueError("invalid Unicode text") from None


@dataclass(frozen=True)
class AndroidAssistantRequest:
    request_id: str
    command: str = field(repr=False)


def parse_request(raw: bytes) -> AndroidAssistantRequest:
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_REQUEST_BYTES:
        raise ValueError("invalid request size")
    try:
        root = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (ValueError, RecursionError):
        raise ValueError("invalid request JSON") from None
    if type(root) is not dict or set(root) != {"schemaVersion", "kind", "requestId", "command"}:
        raise ValueError("invalid shape")
    if type(root["schemaVersion"]) is not int or root["schemaVersion"] != 1 or root["kind"] != "assistant.request":
        raise ValueError("invalid version or kind")
    request_id, command = root["requestId"], root["command"]
    if not isinstance(request_id, str) or _ID.fullmatch(request_id) is None:
        raise ValueError("invalid request id")
    if not isinstance(command, str) or not command.strip() or _utf16_length(command) > 2000:
        raise ValueError("invalid command")
    return AndroidAssistantRequest(request_id, command)


def encode_reply(request: AndroidAssistantRequest, answer: str) -> bytes:
    if (not isinstance(request, AndroidAssistantRequest) or type(request.request_id) is not str
            or _ID.fullmatch(request.request_id) is None):
        raise ValueError("invalid request")
    if not isinstance(answer, str) or not answer.strip() or _utf16_length(answer) > 8000:
        raise ValueError("invalid answer")
    result = json.dumps({"schemaVersion": 1, "kind": "assistant.reply",
                         "requestId": request.request_id, "answer": answer},
                        ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(result) > _MAX_REPLY_BYTES:
        raise ValueError("reply too large")
    return result
