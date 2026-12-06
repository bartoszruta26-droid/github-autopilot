"""Pure integration initialization plan, not a host activation API."""

CORE = ("GitHub", "Superpowers", "Replit", "Context7")
INVOCATION = " ".join("@" + name for name in CORE)
STATUSES = frozenset({"AVAILABLE", "INSTALLED", "NOT_INSTALLED", "NOT_CONNECTED",
                      "UNAVAILABLE", "UNKNOWN"})


def _key(name):
    if (not isinstance(name, str) or not name.strip()
            or any(ord(c) < 32 or ord(c) == 127 for c in name)):
        raise ValueError("Invalid integration name")
    normalized = name.strip().lstrip("@").strip().casefold()
    normalized = " ".join(normalized.replace("-", " ").replace("_", " ").split())
    if not normalized:
        raise ValueError("Invalid integration name")
    # Explicit known aliases, not arbitrary name concatenation.
    return {"browser act": "browseract", "plugincreator": "plugin creator",
            "githubautopilot": "github autopilot"}.get(normalized, normalized)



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

    states = {}
    for name, status in observed.items():
        normalized = _key(name)
        if not isinstance(status, str) or status not in STATUSES:
            raise ValueError("Invalid integration status")
        if normalized in states and states[normalized] != status:
            raise ValueError("Conflicting integration observations")
        states[normalized] = status

    def entry(name):
        status = states.get(_key(name), "UNKNOWN")
        return {"name": name, "status": status,
                "canSuggestInstall": status == "NOT_INSTALLED"}

    core = [entry(name) for name in CORE]
    seen = {_key(name) for name in CORE}
    seen.update({"github autopilot", "github-autopilot", "autopilot"})
    candidates = []
    for name in suggested:
        normalized = _key(name)
        if normalized in seen:
            continue
        seen.add(normalized)
        if normalized == "plugin creator" and not creator_requested:
            continue
        candidates.append(entry(name.strip()))
    return {"invocation": INVOCATION, "core": core, "suggested": candidates,
            "repositoryReady": states.get("github") == "AVAILABLE"}


def retry_plan(observed, *, attempted=(), required_suggested=(), creator_requested=False):
    """Plan one fresh discovery retry per missing integration, per scope.

    attempted records real completed discovery attempts in this session and
    capability scope. Output is an advisory visible mention, not a host call.
    Missing/ disconnected installs require explicit user action.
    """
    if not isinstance(attempted, (list, tuple, set, frozenset)):
        raise ValueError("Expected attempted integration names")
    attempted_keys = {_key(name) for name in attempted}
    plan = startup_plan(observed, suggested=required_suggested,
                        creator_requested=creator_requested)
    retry, manual, unresolved = [], [], []
    for item in plan["core"] + plan["suggested"]:
        name = item["name"].strip().lstrip("@").strip()
        status = item["status"]
        if status == "AVAILABLE":
            continue
        unresolved.append(name)
        if status == "NOT_INSTALLED":
            manual.append({"name": name, "action": "INSTALL"})
        elif status == "NOT_CONNECTED":
            manual.append({"name": name, "action": "CONNECT"})
        elif _key(name) not in attempted_keys:
            retry.append(name)
    return {"retryInvocation": " ".join("@" + name for name in retry),
            "retryNames": retry, "manualActions": manual,
            "unresolved": unresolved,
            "coreAvailable": all(x["status"] == "AVAILABLE" for x in plan["core"]),
            "repositoryReady": plan["repositoryReady"]}


def fast_startup_plan(observed, *, required=(), attempted=(),
                      scope_authorized=False, repo_access=None, target_read=False,
                      creator_requested=False):
    """Choose one next startup action without probing unrelated providers.

    All observations concern the current session and exact authorized scope.
    A named integration is not a requirement by itself. The caller must
    independently determine the capabilities needed for the selected task.
    This planner never authorizes or invokes a tool.
    """
    if any(type(x) is not bool for x in
           (scope_authorized, target_read, creator_requested)):
        raise ValueError("Explicit startup observations required")
    if repo_access is not None and type(repo_access) is not bool:
        raise ValueError("Invalid repository access observation")
    if target_read and repo_access is not True:
        raise ValueError("Target read requires confirmed repository access")
    if not isinstance(required, (list, tuple)) or not isinstance(attempted, (list, tuple, set, frozenset)):
        raise ValueError("Expected required and attempted integration names")
    keys = {_key("GitHub")}
    requested = []
    for name in required:
        key = _key(name)
        if key in {"github autopilot", "autopilot"}:
            raise ValueError("AutoPilot source identity belongs to bootstrap")
        if key == "plugin creator" and not creator_requested:
            raise PermissionError("Plugin Creator requires explicit authorization")
        if key not in keys:
            keys.add(key)
            requested.append(name)
    if not isinstance(observed, dict):
        raise ValueError("Expected observed integration mapping")
    # Deferred status values are irrelevant to this exact operation. Keep
    # name validation, but validate status and alias agreement only for
    # required integrations. Full startup_plan still validates all entries.
    relevant = {name: status for name, status in observed.items()
                if _key(name) in keys}
    plan = startup_plan(relevant, suggested=requested, creator_requested=creator_requested)
    rows = plan["core"] + plan["suggested"]
    selected = [row for row in rows if _key(row["name"]) in keys]
    if {_key(row["name"]) for row in selected} != keys:
        raise ValueError("Required integration was not resolved to a candidate")
    deferred = [row["name"] for row in rows if _key(row["name"]) not in keys]
    attempted_keys = {_key(name) for name in attempted}
    def result(action, integration=None):
        return {"nextAction": action, "integration": integration,
                "requiredNames": [row["name"] for row in selected],
                "deferredNames": deferred,
                "repositoryReady": plan["repositoryReady"],
                "canProceed": action == "EXECUTE_NEXT_TASK"}
    def missing(row):
        status, name = row["status"], row["name"]
        if status in {"NOT_INSTALLED", "NOT_CONNECTED"}:
            return result("REVIEW_CONNECTION", name)
        if _key(name) in attempted_keys:
            return result("BLOCKED_REQUIRED", name)
        return result("DISCOVER_REQUIRED", name)
    if not scope_authorized:
        return result("REVIEW_AUTHORIZATION")
    github = selected[0]
    if github["status"] != "AVAILABLE":
        return missing(github)
    if repo_access is None:
        return result("CHECK_TARGET_ACCESS", "GitHub")
    if repo_access is False:
        return result("STOP_DEPENDENT_WORK", "GitHub")
    if not target_read:
        return result("READ_TARGET", "GitHub")
    for row in selected[1:]:
        if row["status"] != "AVAILABLE":
            return missing(row)
    return result("EXECUTE_NEXT_TASK")
