"""APAPP/1: local, exact application capability selection.

The caller authenticates observations and grants. This module has no network,
secret store, permission API, automatic installation or execution mechanism.
"""
import re
import hashlib
import json
from copy import deepcopy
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


# A deliberately small scalar contract vocabulary; no arbitrary commands,
# executable expressions, paths or implied permission grants.
_MAX_PAYLOAD = 16384
_BINDING = _IDENTITIES + ("session", "revision", "protocolVersion", "capability",
                         "scope", "operation", "contract", "operationKey")
_COMMAND_FIELDS = set(_BINDING) | {"status", "commandId", "payload", "payloadSha256",
    "contractSha256", "discoveryEvidenceId", "evidenceId", "observedAt", "expiresAt", "handoffSha256"}
_RECEIPT_FIELDS = set(_BINDING) | {"commandId", "payloadSha256", "status",
                                   "evidenceId", "observedAt"}


def _canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def _hash(value):
    return hashlib.sha256(_canonical(value)).hexdigest()


def _payload(payload, contract, expected):
    _shape(contract, {"id", "fields"})
    fields = contract["fields"]
    if contract["id"] != expected or not isinstance(fields, dict) or len(fields) > 32:
        raise ValueError("Trusted input contract mismatch")
    if not isinstance(payload, dict) or set(payload) != set(fields):
        raise ValueError("Payload does not match exact contract fields")
    for key, kind in fields.items():
        if not _id(key) or kind not in ("string", "integer", "boolean"):
            raise ValueError("Unsupported scalar contract field")
        value = payload[key]
        valid = ((kind == "string" and isinstance(value, str) and len(value) <= 1024
                  and not any(ord(c) < 32 or ord(c) == 127 for c in value))
                 or (kind == "integer" and type(value) is int and -(2**31) <= value < 2**31)
                 or (kind == "boolean" and type(value) is bool))
        if not valid:
            raise ValueError("Payload field type or size mismatch")
    if len(_canonical(payload)) > _MAX_PAYLOAD:
        raise ValueError("Payload byte limit exceeded")


def _command_id(command):
    return _hash({k: command[k] for k in _BINDING +
                  ("payloadSha256", "contractSha256")})


def prepare_command(rows, grant, *, session, observed_at, authenticated,
                    operation_key, payload, contract):
    """Prepare a local handoff; contract must come from trusted pinned metadata.

    The caller retains one stable operation key, checks idempotency and current
    authorization before transport. No execution or connection is performed.
    """
    readiness = discover(rows, grant, session=session, observed_at=observed_at,
                         authenticated=authenticated)
    if readiness["status"] != "READY":
        return readiness
    if not _opaque(operation_key):
        raise ValueError("Stable operation key required")
    _payload(payload, contract, readiness["contract"])
    command = dict(readiness, status="HANDOFF_READY", operationKey=operation_key,
                   payload=deepcopy(payload), payloadSha256=_hash(payload),
                   contractSha256=_hash(contract))
    command["commandId"] = _command_id(command)
    command["handoffSha256"] = _hash(command)
    return command


def _validate_command(command):
    _shape(command, _COMMAND_FIELDS)
    _identity(command)
    if (command["status"] != "HANDOFF_READY" or command["protocolVersion"] != PROTOCOL
            or not _opaque(command["operationKey"])
            or command["operation"] not in ("read", "write")
            or any(not _id(command[k]) for k in ("capability", "scope", "contract"))
            or any(not _opaque(command[k]) for k in ("evidenceId", "discoveryEvidenceId"))
            or any(not isinstance(command[k], str) or not re.fullmatch(r"[a-f0-9]{64}", command[k])
                   for k in ("commandId", "payloadSha256", "contractSha256", "handoffSha256"))):
        raise ValueError("Invalid handoff identity")
    payload = command["payload"]
    if (not isinstance(payload, dict) or len(payload) > 32
            or any(not _id(k) or type(v) not in (str, int, bool)
                   or (type(v) is int and not -(2**31) <= v < 2**31)
                   or (isinstance(v, str) and (len(v)>1024
                       or any(ord(c)<32 or ord(c)==127 for c in v)))
                   for k, v in payload.items())
            or len(_canonical(payload)) > _MAX_PAYLOAD
            or _hash(payload) != command["payloadSha256"]
            or _command_id(command) != command["commandId"]
            or _hash({k: v for k, v in command.items() if k != "handoffSha256"}) != command["handoffSha256"]
            or _instant(command["observedAt"]) >= _instant(command["expiresAt"])):
        raise ValueError("Handoff content or interval changed")


def verify_receipt(command, receipt, *, authenticated, independent_readback,
                   readback_evidence, observed_at):
    """Classify a supplied observation; never infer or prove a remote effect.

    The retained command must be the actual original handoff. Authentication
    and independent readback are caller-observed facts, not signatures.
    """
    _validate_command(command)
    _shape(receipt, _RECEIPT_FIELDS)
    if type(authenticated) is not bool or type(independent_readback) is not bool:
        raise ValueError("Explicit verification observations required")

    def reconcile(reason):
        return {"status": "RECONCILE", "reason": reason, "commandId": command["commandId"]}

    if not authenticated:
        return reconcile("RECEIPT_AUTHENTICATION_UNCONFIRMED")
    if any(receipt[k] != command[k] or type(receipt[k]) is not type(command[k])
           for k in _BINDING + ("commandId", "payloadSha256")):
        return reconcile("RECEIPT_IDENTITY_MISMATCH")
    if receipt["status"] not in ("SUCCESS", "UNKNOWN", "FAILED", "CANCELLED"):
        raise ValueError("Unknown receipt status")
    if not _opaque(receipt["evidenceId"]) or observed_at is None:
        return reconcile("MISSING_OBSERVATION")
    at, now = _instant(receipt["observedAt"]), _instant(observed_at)
    if not _instant(command["observedAt"]) <= at <= now or at >= _instant(command["expiresAt"]):
        return reconcile("RECEIPT_TIME_UNCONFIRMED")
    if receipt["status"] != "SUCCESS":
        return reconcile("EFFECT_UNCONFIRMED")
    if (not independent_readback or not _opaque(readback_evidence)
            or readback_evidence in (receipt["evidenceId"], command["evidenceId"],
                                    command["discoveryEvidenceId"])):
        return reconcile("INDEPENDENT_READBACK_REQUIRED")
    return {"status": "VERIFIED", "commandId": command["commandId"],
            "receiptEvidenceId": receipt["evidenceId"], "readbackEvidenceId": readback_evidence}


def handoff_recovery_decision(prior, new, *, effect, executor_stopped, authenticated):
    """Advisory classification of a retained handoff; never execute or retry.

    The caller must retain the original in trusted storage, authenticate the
    effect observation and independently confirm executor termination. A fresh
    authorization and clock check, retry budget and atomic reservation remain
    mandatory before any subsequent dispatch. Hashes detect inconsistent data;
    they do not authenticate an attacker-controlled record.
    """
    _validate_command(prior)
    if (effect not in ("UNKNOWN", "PRESENT", "ABSENT")
            or type(executor_stopped) is not bool or type(authenticated) is not bool):
        raise ValueError("Invalid recovery observation")
    if not authenticated or not isinstance(new, dict) or new.get("status") != "HANDOFF_READY":
        return "BLOCKED"
    _validate_command(new)
    if prior["commandId"] != new["commandId"]:
        return "IDENTITY_CONFLICT"
    if _instant(new["observedAt"]) < _instant(prior["observedAt"]):
        return "BLOCKED"
    if effect == "PRESENT":
        return "VERIFY_EXISTING"
    if effect != "ABSENT" or not executor_stopped:
        return "RECONCILE"
    return "RETRY_CANDIDATE"
