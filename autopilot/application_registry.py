"""APAPP/1: local, exact application capability selection.

The caller authenticates observations and grants. This module has no network,
secret store, permission API, automatic installation or execution mechanism.
"""
import re
from autopilot.time_budget import _instant

PROTOCOL = "APAPP/1"
MAX_APPLICATIONS = 256
MAX_CAPABILITIES = 128
_ID = re.compile(r"[a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)*")
_IDENTITIES = ("applicationId", "instanceId", "transportId")
_OBSERVATION = set(_IDENTITIES) | {
    "platform", "protocolVersion", "revision", "session", "observedAt",
    "expiresAt", "evidenceId", "capabilities"}
_CAPABILITY = {"id", "scope", "operation", "contract", "evidenceId"}
_GRANT = set(_IDENTITIES) | {"session", "capability", "scope", "operation",
                            "revision", "authorized", "expiresAt"}


def _id(value):
    return isinstance(value, str) and 1 <= len(value) <= 128 and _ID.fullmatch(value) is not None


def _opaque(value):
    return (isinstance(value, str) and 1 <= len(value) <= 256
            and bool(value.strip()) and not any(ord(c) < 32 or ord(c) == 127 for c in value))


def _shape(row, fields):
    if not isinstance(row, dict) or set(row) != fields:
        raise ValueError("Unexpected application contract fields")


def _identity(row):
    if any(not _id(row[k]) for k in _IDENTITIES) or not _opaque(row["session"]):
        raise ValueError("Invalid application identity")
    if type(row["revision"]) is not int or not 1 <= row["revision"] <= 2**63-1:
        raise ValueError("Invalid discovery revision")
    return tuple(row[k] for k in _IDENTITIES)


def validate_observations(rows):
    """Reject ambiguous identity or malformed metadata before routing."""
    if not isinstance(rows, (list, tuple)) or len(rows) > MAX_APPLICATIONS:
        raise ValueError("Invalid bounded application registry")
    seen = set()
    for row in rows:
        _shape(row, _OBSERVATION)
        key = _identity(row)
        if key in seen:
            raise ValueError("Duplicate application instance and transport")
        seen.add(key)
        if (row["platform"] not in ("linux", "android", "windows", "macos", "web")
                or row["protocolVersion"] != PROTOCOL or not _opaque(row["evidenceId"])):
            raise ValueError("Invalid application observation")
        start, end = _instant(row["observedAt"]), _instant(row["expiresAt"])
        if not 0 < (end-start).total_seconds() <= 3600:
            raise ValueError("Invalid discovery lifetime")
        caps = row["capabilities"]
        if not isinstance(caps, list) or len(caps) > MAX_CAPABILITIES:
            raise ValueError("Invalid bounded capability list")
        ids = set()
        for cap in caps:
            _shape(cap, _CAPABILITY)
            if (not all(_id(cap[k]) for k in ("id", "scope", "contract"))
                    or cap["operation"] not in ("read", "write")
                    or not _opaque(cap["evidenceId"])):
                raise ValueError("Invalid capability contract")
            if cap["id"] in ids:
                raise ValueError("Duplicate application capability")
            ids.add(cap["id"])
    return True


def discover(rows, grant, *, session, observed_at, authenticated):
    """Return local routing readiness only, never dispatch or grant access.

    A successful decision binds the current grant and discovery to the same
    exact application, instance, transport, revision, capability and scope.
    Authentication and revocation must be independently checked by caller.
    """
    validate_observations(rows)
    _shape(grant, _GRANT)
    key = _identity(grant)
    if (not _opaque(session) or type(authenticated) is not bool
            or type(grant["authorized"]) is not bool
            or not _opaque(grant["scope"]) or not _opaque(grant["capability"])
            or grant["operation"] not in ("read", "write")):
        raise ValueError("Invalid grant or authentication observation")
    expiry = _instant(grant["expiresAt"])

    def denied(reason):
        return {"status": "BLOCKED", "reason": reason}

    if not authenticated or not grant["authorized"]:
        return denied("AUTHORIZATION_UNCONFIRMED")
    if grant["session"] != session:
        return denied("STALE_SESSION")
    if not _id(grant["scope"]) or not _id(grant["capability"]):
        return denied("INVALID_SCOPE")
    if observed_at is None:
        return denied("OBSERVE_CLOCK")
    now = _instant(observed_at)
    if now >= expiry:
        return denied("GRANT_EXPIRED")
    row = next((r for r in rows if tuple(r[k] for k in _IDENTITIES) == key), None)
    if row is None:
        return denied("APPLICATION_NOT_OBSERVED")
    if row["session"] != session or row["revision"] != grant["revision"]:
        return denied("STALE_DISCOVERY")
    if now < _instant(row["observedAt"]):
        return denied("CLOCK_REGRESSED")
    if now >= _instant(row["expiresAt"]):
        return denied("DISCOVERY_EXPIRED")
    cap = next((c for c in row["capabilities"] if c["id"] == grant["capability"]), None)
    if cap is None or any(cap[k] != grant[k] for k in ("scope", "operation")):
        return denied("CAPABILITY_OR_SCOPE_MISMATCH")
    return {"status": "READY", **{k: row[k] for k in _IDENTITIES},
            "session": session, "revision": row["revision"], "protocolVersion": PROTOCOL,
            "capability": cap["id"], "scope": cap["scope"], "operation": cap["operation"],
            "contract": cap["contract"], "evidenceId": cap["evidenceId"],
            "discoveryEvidenceId": row["evidenceId"], "observedAt": now.isoformat(),
            "expiresAt": min(expiry, _instant(row["expiresAt"])).isoformat()}
