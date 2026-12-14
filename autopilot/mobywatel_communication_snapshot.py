"""Strict local validation of a user-shared, unverified Android diagnostic snapshot."""

import json
from dataclasses import dataclass

KIND = "mobywatel.communication.snapshot"
SOURCE = "ANDROID_LOCAL_UNVERIFIED"
STATUS = "SNAPSHOT_RECEIVED_UNVERIFIED"
MAX_BYTES = 4096
MAX_EVENTS = 1000
COMPONENTS = ("MAIL", "NEXTCLOUD", "CARDDAV", "TOR", "AI", "MOODLE", "JOOMLA", "CHATGPT")
LEVELS = frozenset(("OFF", "ERROR", "DEBUG", "VERBOSE"))
ERRORS = frozenset(("AUTHENTICATION", "TLS", "DNS", "TIMEOUT", "CONNECTION",
                    "CONFIGURATION", "MAIL", "OTHER", "HTTP_STATUS", "PERMISSION",
                    "RATE_LIMIT", "SERVER", "SERVICE_UNAVAILABLE", "PROTOCOL", "CONFLICT"))


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _reject_constant(_):
    raise ValueError("invalid numeric constant")


@dataclass(frozen=True)
class CommunicationGroup:
    component: str
    event_count: int
    error_count: int
    last_error: str | None


@dataclass(frozen=True)
class CommunicationSnapshot:
    level: str
    components: tuple[CommunicationGroup, ...]

    @property
    def status(self) -> str:
        return STATUS

    @property
    def retained_event_count(self) -> int:
        return sum(group.event_count for group in self.components)


def parse_snapshot(raw: bytes) -> CommunicationSnapshot:
    """Parse only bounded data; no transport, authorization or command execution."""
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES:
        raise ValueError("invalid snapshot size")
    try:
        root = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs,
                          parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        raise ValueError("invalid snapshot JSON") from None
    if type(root) is not dict or set(root) != {
        "schemaVersion", "kind", "source", "level", "components"
    }:
        raise ValueError("invalid snapshot shape")
    if type(root["schemaVersion"]) is not int or root["schemaVersion"] != 1:
        raise ValueError("unsupported snapshot version")
    if root["kind"] != KIND or root["source"] != SOURCE:
        raise ValueError("invalid snapshot identity")
    level = root["level"]
    if type(level) is not str or level not in LEVELS:
        raise ValueError("invalid diagnostic level")
    groups = root["components"]
    if type(groups) is not list or len(groups) != len(COMPONENTS):
        raise ValueError("invalid component count")
    result = []
    for expected, item in zip(COMPONENTS, groups):
        if type(item) is not dict or set(item) != {
            "component", "eventCount", "errorCount", "lastError"
        } or item["component"] != expected:
            raise ValueError("invalid component")
        events, errors, category = item["eventCount"], item["errorCount"], item["lastError"]
        if type(events) is not int or type(errors) is not int or not 0 <= errors <= events <= MAX_EVENTS:
            raise ValueError("invalid event counts")
        if category is not None and (type(category) is not str or category not in ERRORS):
            raise ValueError("invalid error category")
        if errors == 0 and category is not None:
            raise ValueError("inconsistent error category")
        result.append(CommunicationGroup(expected, events, errors, category))
    snapshot = CommunicationSnapshot(level, tuple(result))
    if snapshot.retained_event_count > MAX_EVENTS:
        raise ValueError("invalid total event count")
    return snapshot
