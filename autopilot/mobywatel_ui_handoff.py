"""Prepare user-mediated Android UI handoffs. No native dispatch or remote device control."""
import json
import re
import uuid
from dataclasses import dataclass, field

_ID = re.compile(r"[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}")
ACTIONS = ("SHOW_MESSAGE", "OPEN_APP")
MAX_BYTES = 4096


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


@dataclass(frozen=True)
class PreparedUiHandoff:
    request_id: str
    action: str
    payload: bytes = field(repr=False)

    @property
    def status(self):
        return "HANDOFF_READY"


def prepare_ui_handoff(action: str, message: str | None = None) -> PreparedUiHandoff:
    """Only prepares a payload; caller must use an observed user-approved share channel."""
    if action not in ACTIONS:
        raise ValueError("unsupported action")
    if action == "SHOW_MESSAGE":
        if type(message) is not str or not message.strip() or len(message.encode("utf-16-le")) // 2 > 1000:
            raise ValueError("invalid message")
        if any((ord(c) < 32 or 127 <= ord(c) <= 159) and c not in "\n\t" for c in message):
            raise ValueError("invalid message")
    elif message is not None:
        raise ValueError("unexpected message")
    request_id = str(uuid.uuid4())
    data = {"schemaVersion": 1, "kind": "assistant.android.command",
            "requestId": request_id, "action": action}
    if message is not None:
        data["message"] = message
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(payload) > MAX_BYTES:
        raise ValueError("payload too large")
    return PreparedUiHandoff(request_id, action, payload)


def read_display_result(raw: bytes, prepared: PreparedUiHandoff) -> str:
    """Correlation only: this is not authenticated evidence of execution."""
    if not isinstance(prepared, PreparedUiHandoff) or prepared.action != "SHOW_MESSAGE":
        raise ValueError("unsupported expected result")
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES:
        raise ValueError("invalid result size")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (ValueError, RecursionError):
        raise ValueError("invalid result") from None
    if type(data) is not dict or set(data) != {"schemaVersion", "kind", "requestId", "action", "status"}:
        raise ValueError("invalid result shape")
    if (type(data["schemaVersion"]) is not int or data["schemaVersion"] != 1
        or data["kind"] != "assistant.android.result"
        or type(prepared.request_id) is not str
        or not _ID.fullmatch(prepared.request_id)
        or data["requestId"] != prepared.request_id
        or data["action"] != prepared.action
        or data["status"] != "MESSAGE_DISPLAYED_LOCAL_UNVERIFIED"):
        raise ValueError("unmatched result")
    return "CORRELATED_UNVERIFIED"
