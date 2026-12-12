"""Cooperative portfolio admission layered over the existing multi-repo planner.

No execution, billing, host timer or distributed lease. Persist each returned
reservation with a real CAS before starting work. A reservation is a charged
start allowance, not a completion, and survives failures and restarts.
"""
from copy import deepcopy
from autopilot.concurrency import session_state_key
from autopilot.checkpoint import MAX_OPERATION_ATTEMPTS
from autopilot.multi_repo import select_next
from autopilot.time_budget import start_budget, observe_budget, validate_budget, MAX_SECONDS


def _integer(value, lo, hi):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError("Invalid integer budget or priority")
    return value


def _key(repository, task_id):
    if not isinstance(task_id, str) or not task_id.strip() or "#" in task_id:
        raise ValueError("Invalid task identity")
    return repository.lower() + "#" + task_id


def _scope_entry(project):
    """Pin explicit logical session identity, preserving legacy sessionless state."""
    entry = {"branch": project["branch"], "priority": project["priority"]}
    checkpoint = project["checkpoint"]
    if "sessionId" in checkpoint:
        # select_next validates checkpoint semantics, including sessionId.
        # Never silently adopt a later chat's state under the same branch.
        entry["sessionId"] = checkpoint["sessionId"]
    return entry


def start_portfolio(projects, observed_at, *, minutes, max_starts,
                    project_caps=None, reserve_seconds=60, aging_per_turn=0):
    """Pin explicit run scope and limits; max_starts includes retries."""
    _integer(max_starts, 1, 10000)
    _integer(reserve_seconds, 0, MAX_SECONDS)
    _integer(aging_per_turn, 0, 100)
    select_next(projects)
    scope = {}
    for p in projects:
        session_state_key(p["repository"], p["branch"], "portfolio")
        scope[p["repository"].lower()] = _scope_entry(p)
    caps = {} if project_caps is None else project_caps
    if not isinstance(caps, dict) or not set(caps) <= set(scope):
        raise ValueError("Project caps outside scope or not canonical")
    for value in caps.values():
        _integer(value, 0, max_starts)
    return dict(clock=start_budget(observed_at, minutes=minutes),
                maxStarts=max_starts, projectCaps=dict(caps), scope=scope,
                reserveSeconds=reserve_seconds, agingPerTurn=aging_per_turn,
                revision=0, reservations=[])


def _validate(state, projects):
    if not isinstance(state, dict) or set(state) != {
            "clock", "maxStarts", "projectCaps", "scope", "reserveSeconds",
            "agingPerTurn", "revision", "reservations"}:
        raise ValueError("Invalid saved portfolio budget")
    validate_budget(state["clock"])
    maximum = _integer(state["maxStarts"], 1, 10000)
    _integer(state["reserveSeconds"], 0, MAX_SECONDS)
    _integer(state["agingPerTurn"], 0, 100)
    scope = {}
    tasks = {}
    for p in projects:
        session_state_key(p["repository"], p["branch"], "portfolio")
        repo = p["repository"].lower()
        if repo in scope:
            raise ValueError("Duplicate repository")
        scope[repo] = _scope_entry(p)
        for t in p["checkpoint"]["tasks"]:
            tasks[_key(repo, t["id"])] = t
    saved_scope = state["scope"]
    if (not isinstance(saved_scope, dict) or
            any(not isinstance(entry, dict) or type(entry.get("priority")) is not int
                for entry in saved_scope.values()) or scope != saved_scope):
        raise ValueError("Portfolio scope or priority changed; reconcile policy")
    caps = state["projectCaps"]
    if not isinstance(caps, dict) or not set(caps) <= set(scope):
        raise ValueError("Invalid saved project caps")
    for value in caps.values():
        _integer(value, 0, maximum)
    rows = state["reservations"]
    if not isinstance(rows, list) or len(rows) > maximum:
        raise ValueError("Invalid reservation ledger")
    if _integer(state["revision"], 0, maximum) != len(rows):
        raise ValueError("Reservation revision mismatch")
    seen, counts, last = set(), dict.fromkeys(scope, 0), {}
    last_attempt = {}
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != {"taskKey", "attempt", "estimatedSeconds"}:
            raise ValueError("Invalid reservation")
        key = row["taskKey"]
        if not isinstance(key, str) or key not in tasks:
            raise ValueError("Reserved task missing from retained checkpoint")
        attempt = _integer(row["attempt"], 1, MAX_OPERATION_ATTEMPTS)
        _integer(row["estimatedSeconds"], 1, MAX_SECONDS)
        if (key, attempt) in seen:
            raise ValueError("Duplicate reservation")
        if key in last_attempt and attempt != last_attempt[key] + 1:
            raise ValueError("Nonconsecutive reservation attempts")
        last_attempt[key] = attempt
        seen.add((key, attempt))
        repo = key.split("#", 1)[0]
        counts[repo] += 1
        last[repo] = i
        if counts[repo] > caps.get(repo, maximum):
            raise ValueError("Project cap exceeded")
    return tasks, counts, last, seen


def plan_portfolio(state, projects, *, observed_at, estimates,
                   observed_heads=None, confirmed_dependencies=(),
                   confirmed_operations=(), confirmed_absences=()):
    """Return one advisory action and updated clock; never mutate inputs."""
    # Validate all existing checkpoint invariants before admission decisions.
    select_next(projects, observed_heads=observed_heads,
                confirmed_dependencies=confirmed_dependencies,
                confirmed_operations=confirmed_operations, observed_at=observed_at)
    tasks, counts, last, seen = _validate(state, projects)
    if not isinstance(estimates, dict) or not set(estimates) <= set(tasks):
        raise ValueError("Unknown task estimate")
    for value in estimates.values():
        _integer(value, 1, MAX_SECONDS)
    if not isinstance(confirmed_absences, (list, tuple, set, frozenset)):
        raise ValueError("Invalid confirmed absence collection")
    absences = set()
    for pair in confirmed_absences:
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2
                or not isinstance(pair[0], str) or type(pair[1]) is not int
                or tuple(pair) not in seen):
            raise ValueError("Unknown reservation absence")
        if tasks[pair[0]].get("attempts", 0) < pair[1]:
            raise ValueError("Checkpoint does not reflect reconciled attempt")
        absences.add(tuple(pair))
    # An unrecorded reservation or a READY/BLOCKED retry without authoritative
    # absence leaves its entire branch unsafe for new mutations.
    unresolved = set()
    for key, attempt in seen:
        task = tasks[key]
        if (task.get("attempts", 0) < attempt or
                (task["state"] in {"READY", "BLOCKED"} and (key, attempt) not in absences)):
            unresolved.add(key.split("#", 1)[0])
    # A checkpoint may predate this portfolio's first reservation, but
    # once charged, subsequent attempts must not silently skip a charge.
    latest_reserved = {}
    for key, attempt in seen:
        latest_reserved[key] = max(attempt, latest_reserved.get(key, 0))
    gaps = {key for key, attempt in latest_reserved.items()
            if tasks[key]["state"] in {"READY", "BLOCKED"}
            and tasks[key].get("attempts", 0) > attempt}
    unresolved.update(key.split("#", 1)[0] for key in gaps)
    clock = observe_budget(state["clock"], observed_at,
                           reserve_seconds=state["reserveSeconds"])
    updated = deepcopy(state)
    updated["clock"] = clock["budget"]
    total = len(state["reservations"])
    remaining = state["maxStarts"] - total
    result = dict(state=updated, time=clock, remainingStarts=remaining,
                  projectStarts=counts, excluded={})
    if clock["state"] in {"OBSERVE_CLOCK", "CLOCK_REGRESSED", "TIME_END"}:
        return dict(result, action=clock["state"], repository=None, taskId=None)
    # The portfolio reserve belongs to its shared clock. A project may also
    # have a shorter hard deadline that must cover the task estimate itself.
    project_seconds = {}
    for project in projects:
        budget = project["checkpoint"].get("timeBudget")
        if budget is not None:
            observation = observe_budget(budget, observed_at)
            project_seconds[project["repository"].lower()] = observation["remainingSeconds"] or 0
    eligible = set()
    for key, task in tasks.items():
        repo = key.split("#", 1)[0]
        if task["state"] != "READY":
            continue
        attempt = task.get("attempts", 0) + 1
        reason = None
        if key in gaps:
            reason = "RESERVATION_ATTEMPT_GAP"
        elif (key, attempt) in seen:
            reason = "RESERVATION_UNRECONCILED"
        elif repo in unresolved:
            reason = "BRANCH_RESERVATION_UNRECONCILED"
        elif attempt > MAX_OPERATION_ATTEMPTS:
            reason = "ATTEMPTS_EXHAUSTED"
        elif remaining <= 0:
            reason = "START_LIMIT"
        elif counts[repo] >= state["projectCaps"].get(repo, state["maxStarts"]):
            reason = "PROJECT_LIMIT"
        elif key not in estimates:
            reason = "ESTIMATE_MISSING"
        elif clock["state"] != "RUNNING" or estimates[key] + state["reserveSeconds"] > clock["remainingSeconds"]:
            reason = "TIME_FIT"
        elif repo in project_seconds and estimates[key] > project_seconds[repo]:
            reason = "PROJECT_TIME_FIT"
        if reason is None:
            eligible.add(key)
        else:
            result["excluded"][key] = reason
    # Aging is an opt-in bounded score; original priorities remain immutable.
    ranked = projects
    if state["agingPerTurn"] and total:
        ranked = []
        for project in projects:
            repo = project["repository"].lower()
            turns = total - 1 - last.get(repo, -1)
            priority = min(100, project["priority"] + turns * state["agingPerTurn"])
            ranked.append(dict(project, priority=priority))
    cursor = state["reservations"][-1]["taskKey"].split("#", 1)[0] if total else None
    choice = select_next(ranked, last_repository=cursor, observed_heads=observed_heads,
                         confirmed_dependencies=confirmed_dependencies,
                         confirmed_operations=confirmed_operations, execute_keys=eligible, observed_at=observed_at)
    if choice["action"] == "BLOCKED" and result["excluded"]:
        choice["action"] = ("BATCH_END" if remaining == 0 else
                            "TIME_DRAIN" if clock["state"] == "DRAIN" else
                            "ADMISSION_BLOCKED")
    if choice["action"] == "EXECUTE":
        key = _key(choice["repository"], choice["taskId"])
        choice["attempt"] = tasks[key].get("attempts", 0) + 1
        choice["estimatedSeconds"] = estimates[key]
    return dict(result, **choice)


def reserve_start(state, projects, *, expected_revision, repository, task_id, **observations):
    """Replan from fresh observations, charge one start and return new state.

    The caller must CAS-save the entire state before the external effect.
    Do not execute from an unpersisted decision or retry a lost CAS.
    """
    if (not isinstance(state, dict) or type(expected_revision) is not int
            or state.get("revision") != expected_revision):
        raise ValueError("Stale portfolio revision")
    decision = plan_portfolio(state, projects, **observations)
    if (decision["action"], decision["repository"], decision["taskId"]) != (
            "EXECUTE", repository, task_id):
        raise ValueError("Task no longer admissible")
    key = _key(repository, task_id)
    updated = decision["state"]
    updated["reservations"].append(dict(taskKey=key,
        attempt=decision["attempt"],
        estimatedSeconds=decision["estimatedSeconds"]))
    updated["revision"] += 1
    return updated
