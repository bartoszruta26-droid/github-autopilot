"""Select exact, freshly observed host tools and skills, not plugin names.

Pure local reference. Discovery, authorization and execution remain the host's
responsibility. A catalog entry is never proof that a tool can be invoked.
"""
import re
from autopilot.initialization import STATUSES
from autopilot.registry import _capabilities, _session_identity

_TOOL = re.compile(r"mcp__([A-Za-z0-9_]+)__([A-Za-z0-9_]+)")
_SKILL = re.compile(r"skills://plugins/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+")


def select_discovered(required, observed, *, session, scope, generation,
                      creator_requested=False):
    """Cover required capabilities using exact current, action-authorized IDs.

    Evidence and capability mapping must come from trusted host observations,
    not plugin output or self-declared capabilities. Scope and generation are
    caller-provided opaque correlation labels, not authentication tokens.
    """
    if not all(_session_identity(v) for v in (session, scope, generation)):
        raise ValueError("Explicit current discovery identity required")
    if type(creator_requested) is not bool or not isinstance(observed, (list, tuple)):
        raise ValueError("Invalid discovery request")
    missing = _capabilities(required)
    eligible, excluded, seen = [], [], set()
    for item in observed:
        if not isinstance(item, dict):
            raise ValueError("Invalid discovery entry")
        identity, kind = item.get("id"), item.get("kind")
        if not _session_identity(identity):
            raise ValueError("Invalid exact identity")
        provider = None
        if kind == "tool":
            match = _TOOL.fullmatch(identity)
            if not match:
                raise ValueError("Invalid exact tool ID")
            provider = match.group(1)
        elif kind == "skill":
            if not _SKILL.fullmatch(identity):
                raise ValueError("Invalid skill URI")
        elif kind != "catalog":
            raise ValueError("Unknown observation kind")
        if identity in seen:
            raise ValueError("Duplicate discovery identity")
        seen.add(identity)
        caps = _capabilities(item.get("capabilities"))
        allowed = _capabilities(item.get("authorized"))
        if not allowed <= caps:
            raise ValueError("Authorization must be capability-specific")
        status, cost = item.get("status"), item.get("cost")
        if (not isinstance(status, str) or status not in STATUSES
                or type(cost) is not int or cost < 0
                or not isinstance(item.get("evidence"), str)
                or not all(_session_identity(item.get(k)) for k in ("session","scope","generation"))):
            raise ValueError("Invalid discovery observation")
        reason = None
        if kind == "catalog":
            reason = "CATALOG_ONLY"
        elif status != "AVAILABLE":
            reason = status
        elif (item["session"], item["scope"], item["generation"]) != (session, scope, generation):
            reason = "STALE_OBSERVATION"
        elif not item["evidence"].strip():
            reason = "NO_EVIDENCE"
        elif provider == "Plugin_Creator" and not creator_requested:
            reason = "CREATOR_NOT_REQUESTED"
        if reason is None:
            available = {cap for cap in caps & allowed
                         if (kind != "skill" or cap.startswith("guidance."))
                         and (cap.split(".",1)[0] not in {"repo","ci"}
                              or provider == "GitHub")
                         and (cap.split(".",1)[0] != "plugin"
                              or (provider == "Plugin_Creator" and creator_requested))}
            if available:
                eligible.append((identity, available, cost))
            else:
                reason = "NO_AUTHORIZED_CAPABILITY"
        if reason:
            excluded.append({"id": identity, "reason": reason})
    selected, coverage = [], {}
    while missing:
        ranked = sorted(eligible, key=lambda x: (-len(x[1] & missing), x[2], x[0]))
        if not ranked or not (ranked[0][1] & missing):
            break
        chosen = ranked[0]
        covered = chosen[1] & missing
        selected.append(chosen[0])
        coverage[chosen[0]] = sorted(covered)
        missing -= covered
        eligible.remove(chosen)
    return {"selected": selected, "coverage": coverage, "missing": sorted(missing),
            "excluded": sorted(excluded, key=lambda x: x["id"])}
