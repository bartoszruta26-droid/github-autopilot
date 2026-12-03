"""Deterministic capability router for observed, authorized integrations.

Developer-side helper; it cannot discover or activate host tools on its own.
"""
import re
from autopilot.initialization import STATUSES, _key


def _name(value):
    if (not isinstance(value, str) or
            any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError("Invalid name")
    return _key(value)


def _session_identity(value):
    return (isinstance(value, str) and bool(value.strip())
            and not any(ord(ch) < 32 or ord(ch) == 127 for ch in value))


def _capabilities(values):
    if not isinstance(values, (list, tuple)) or any(
            not isinstance(v, str) or not re.fullmatch(r"[a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)*", v) for v in values):
        raise ValueError("Expected capability identifiers")
    return set(values)


def select_capabilities(required, candidates, *, session, creator_requested=False):
    """Greedy coverage, then cost and normalized name; no side effects.

    AVAILABLE, a current session, nonblank evidence and explicit authorization
    are necessary, not proof by themselves. The caller must independently verify
    that evidence and authorization cover each advertised capability.
    """
    if not _session_identity(session):
        raise ValueError("Session identity required")
    if type(creator_requested) is not bool or not isinstance(candidates, (list, tuple)):
        raise ValueError("Invalid routing request")
    missing = _capabilities(required)
    seen, eligible, excluded = set(), [], []
    for item in candidates:
        if not isinstance(item, dict):
            raise ValueError("Invalid registry entry")
        name = item.get("name")
        key = _name(name)
        if key in seen:
            raise ValueError("Duplicate integration alias")
        seen.add(key)
        caps = _capabilities(item.get("capabilities"))
        status = item.get("status")
        if not isinstance(status, str) or status not in STATUSES:
            raise ValueError("Invalid status")
        cost = item.get("cost")
        if type(cost) is not int or cost < 0 or type(item.get("authorized")) is not bool:
            raise ValueError("Invalid cost or authorization")
        evidence = item.get("evidence")
        if not isinstance(evidence, str) or not _session_identity(item.get("session")):
            raise ValueError("Invalid observation")
        reason = None
        if status != "AVAILABLE":
            reason = status
        elif item["session"] != session:
            reason = "STALE_SESSION"
        elif not evidence.strip():
            reason = "NO_EVIDENCE"
        elif not item["authorized"]:
            reason = "NOT_AUTHORIZED"
        elif key == "plugin creator" and not creator_requested:
            reason = "CREATOR_NOT_REQUESTED"
        if reason:
            excluded.append({"name": name, "reason": reason})
            continue
        caps = {cap for cap in caps
                if (cap.split(".", 1)[0] not in {"repo", "ci"} or key == "github")
                and (cap.split(".", 1)[0] != "plugin"
                     or (key == "plugin creator" and creator_requested))}
        eligible.append((key, name, caps, cost))
    selected, coverage = [], {}
    while missing:
        ranked = sorted(eligible, key=lambda x: (-len(x[2] & missing), x[3], x[0]))
        if not ranked or not (ranked[0][2] & missing):
            break
        chosen = ranked[0]
        covered = chosen[2] & missing
        selected.append(chosen[1])
        coverage[chosen[1]] = sorted(covered)
        missing -= covered
        eligible.remove(chosen)
    return {"selected": selected, "coverage": coverage, "missing": sorted(missing),
            "excluded": sorted(excluded, key=lambda x: _name(x["name"]))}
