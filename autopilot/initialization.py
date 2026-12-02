"""Pure integration initialization plan, not a host activation API."""

CORE = ("GitHub", "Superpowers", "Replit", "Context7")
INVOCATION = " ".join("@" + name for name in CORE)
STATUSES = frozenset({"AVAILABLE", "INSTALLED", "NOT_INSTALLED", "NOT_CONNECTED",
                      "UNAVAILABLE", "UNKNOWN"})


def startup_plan(observed, suggested=(), *, creator_requested=False):
    """Report core first, then unique suggested candidates.

    Observations must come from the current host. AVAILABLE means a relevant
    tool or skill is exposed, not that any particular mutation is authorized.
    This planner neither installs plugins nor calls external services.
    """
    if not isinstance(observed, dict):
        raise ValueError("Expected observed integration mapping")
    if type(creator_requested) is not bool:
        raise ValueError("Expected explicit boolean creator_requested")
    if not isinstance(suggested, (list, tuple)):
        raise ValueError("Expected ordered suggested candidates")

    def key(name):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Invalid integration name")
        normalized = name.strip().lstrip("@").strip().casefold()
        normalized = " ".join(normalized.replace("-", " ").replace("_", " ").split())
        if not normalized:
            raise ValueError("Invalid integration name")
        return normalized

    states = {}
    for name, status in observed.items():
        normalized = key(name)
        if not isinstance(status, str) or status not in STATUSES:
            raise ValueError("Invalid integration status")
        if normalized in states and states[normalized] != status:
            raise ValueError("Conflicting integration observations")
        states[normalized] = status

    def entry(name):
        status = states.get(key(name), "UNKNOWN")
        return {"name": name, "status": status,
                "canSuggestInstall": status == "NOT_INSTALLED"}

    core = [entry(name) for name in CORE]
    seen = {key(name) for name in CORE}
    seen.update({"github autopilot", "github-autopilot", "autopilot"})
    candidates = []
    for name in suggested:
        normalized = key(name)
        if normalized in seen:
            continue
        seen.add(normalized)
        if normalized == "plugin creator" and not creator_requested:
            continue
        candidates.append(entry(name.strip()))
    return {"invocation": INVOCATION, "core": core, "suggested": candidates,
            "repositoryReady": states.get("github") == "AVAILABLE"}
