"""Semantic validation and resume planning for durable task checkpoints.

The JSON Schema checks document structure; this function rejects graph defects
that cannot be expressed as ordinary JSON Schema constraints.
"""

from collections import defaultdict, deque
from copy import deepcopy
import json
import math
import os
import stat
from pathlib import Path
import re
import tempfile

from autopilot.bootstrap import validate_branch_name
from autopilot.time_budget import (observe_budget, validate_budget, _instant, validate_retry_after,
                                   observe_retry_after, validate_retry_history, make_retry_after)
from autopilot.concurrency import exclusive_file_lock, validate_session_id

MAX_OPERATION_ATTEMPTS = 3


def _identity(value):
    return (isinstance(value, str) and bool(value.strip())
            and not any(ord(c) < 32 or ord(c) == 127 for c in value))


def has_execution_history(task):
    """Distinguish a planned operation key from observed execution history."""
    return (task["state"] in {"ACTIVE", "VERIFY", "DONE"}
            or bool(task["evidence"]) or "commitSha" in task
            or task.get("attempts", 0) > 0)


def same_dependencies(prior, current):
    """Dependency order is not semantic; a changed dependency set is."""
    return (set(prior["dependsOn"]) == set(current["dependsOn"])
            and set(prior.get("externalDependsOn", []))
            == set(current.get("externalDependsOn", [])))


def requires_verification(task):
    """Recorded effect is a recovery obligation, not independent proof."""
    return task["state"] == "VERIFY" or (
        task["state"] in {"READY", "BLOCKED"} and "commitSha" in task)


def validate_dependencies(tasks):
    """Return all task IDs, or raise ValueError for invalid dependency graphs."""
    if not isinstance(tasks, list):
        raise ValueError("Tasks must be a list")
    graph = {}
    for task in tasks:
        if not isinstance(task, dict):
            raise ValueError("Each task must be an object")
        key = task.get("id")
        deps = task.get("dependsOn")
        if not _identity(key):
            raise ValueError("Invalid task identity")
        if key in graph:
            raise ValueError(f"Duplicate task: {key}")
        if not isinstance(deps, list) or any(
            not isinstance(dep, str) or not dep.strip() for dep in deps
        ):
            raise ValueError(f"Dependencies must be non-empty strings: {key}")
        if len(deps) != len(set(deps)):
            raise ValueError(f"Duplicate dependency: {key}")
        graph[key] = deps

    # Build the reverse edges while checking references. Keep the original
    # dependency lists read-only instead of retaining a second copy per task.
    if not any(graph.values()):
        return set(graph)

    dependents = defaultdict(list)
    remaining = {}
    for key, deps in graph.items():
        remaining[key] = len(deps)
        for dep in deps:
            if dep not in graph:
                missing = sorted(ref for ref in deps if ref not in graph)
                raise ValueError(f"Unknown dependencies for {key}: {missing}")
            dependents[dep].append(key)
    ready = deque(key for key, count in remaining.items() if count == 0)
    resolved = set()
    while ready:
        key = ready.popleft()
        resolved.add(key)
        for dependent in dependents.get(key, ()):
            remaining[dependent] -= 1
            if remaining[dependent] == 0:
                ready.append(dependent)
    if len(resolved) != len(graph):
        raise ValueError("Dependency cycle")
    return resolved



def next_adaptive_target(target, verified_units, regressions, interventions,
                         overloaded, external_failure):
    """Determine the next goal from verified task outcomes, not commit count."""
    for name, value in (("target", target), ("verified_units", verified_units),
                        ("regressions", regressions), ("interventions", interventions)):
        if type(value) is not int or value < (1 if name == "target" else 0):
            raise ValueError(f"{name} must be a non-negative integer (target >= 1)")
    if type(overloaded) is not bool or type(external_failure) is not bool:
        raise ValueError("Failure flags must be booleans")
    if regressions:
        return max(1, target - 1), "regression"
    if overloaded:
        return max(1, target - 1), "overload"
    if external_failure:
        return target, "external_failure"
    if interventions:
        return target, "intervention"
    if verified_units >= target:
        return target + 1, "success"
    return target, "incomplete"


def validate_profile_state(checkpoint):
    """Validate persisted pass identity without deriving execution evidence."""
    if "profilePass" not in checkpoint:
        return
    row = checkpoint["profilePass"]
    ids = {task["id"] for task in checkpoint["tasks"]}
    if (not isinstance(row, dict) or set(row) != {"passNumber", "passWindow", "commitCounts"}
            or type(row["passNumber"]) is not int or not 1 <= row["passNumber"] <= 1000000
            or not isinstance(row["commitCounts"], dict)
            or any(key not in ids or type(n) is not int or n < 0
                   for key, n in row["commitCounts"].items())
            or "timeBudget" not in checkpoint):
        raise ValueError("Invalid persisted profile state")
    window = row["passWindow"]
    if window is None:
        if row["passNumber"] == 1 or row["commitCounts"]:
            raise ValueError("Invalid empty profile window")
        return
    if (not isinstance(window, dict) or set(window) != {"schema", "scope", "taskIds"}
            or window["schema"] != "PROFILE-PASS-WINDOW-1"
            or not isinstance(window["scope"], dict)
            or not isinstance(window["taskIds"], list)
            or any(not isinstance(key, str) or key not in ids for key in window["taskIds"])
            or len(set(window["taskIds"])) != len(window["taskIds"])):
        raise ValueError("Invalid persisted profile window")
    scope = window["scope"]
    budget = checkpoint["timeBudget"]
    if (set(scope) != {"repository", "branch", "sessionId", "passNumber", "startedAt",
                       "deadlineAt", "bounds", "repairIds", "roadmapSha256"}
            or type(scope["passNumber"]) is not int
            or not isinstance(scope["bounds"], list) or len(scope["bounds"]) != 4
            or any(type(n) is not int or not 1 <= n <= 10000 for n in scope["bounds"])
            or not isinstance(scope["repairIds"], list)
            or any(not isinstance(key, str) or key not in ids for key in scope["repairIds"])
            or len(set(scope["repairIds"])) != len(scope["repairIds"])
            or not isinstance(scope["roadmapSha256"], str)
            or not re.fullmatch(r"[a-f0-9]{64}", scope["roadmapSha256"])):
        raise ValueError("Invalid profile scope")
    for key, expected in (("repository", checkpoint.get("repository")),
                          ("branch", checkpoint.get("branch")),
                          ("sessionId", checkpoint.get("sessionId")),
                          ("passNumber", row["passNumber"]),
                          ("startedAt", budget["startedAt"]),
                          ("deadlineAt", budget["deadlineAt"])):
        if key not in scope or scope[key] != expected:
            raise ValueError("Persisted profile scope mismatch")


def validate_profile_history(previous, current):
    if "profilePass" not in previous:
        return
    if "profilePass" not in current:
        raise ValueError("Saved profile state cannot disappear")
    old, new = previous["profilePass"], current["profilePass"]
    if new["passNumber"] == old["passNumber"]:
        if old["passWindow"] is not None and new["passWindow"] != old["passWindow"]:
            raise ValueError("Existing profile window cannot change")
        if any(new["commitCounts"].get(k, 0) < n for k, n in old["commitCounts"].items()):
            raise ValueError("Saved profile counts cannot regress")
    elif new["passNumber"] == old["passNumber"] + 1:
        if old["passWindow"] is None or new["passWindow"] is not None or new["commitCounts"]:
            raise ValueError("Invalid profile pass transition")
        done = {task["id"] for task in current["tasks"] if task["state"] == "DONE"}
        members = set(old["passWindow"]["taskIds"])
        if old["passNumber"] == 1:
            if not set(old["passWindow"]["scope"]["repairIds"]) <= done:
                raise ValueError("Unresolved repair pass cannot advance")
        elif members - done and not all(old["commitCounts"].get(k, 0) >= old["passWindow"]["scope"]["bounds"][3]
                                        for k in members - done):
            raise ValueError("Unresolved profile members cannot advance")
    else:
        raise ValueError("Profile pass number must advance exactly one")


def validate_checkpoint(checkpoint):
    """Validate checkpoint semantics that JSON Schema alone cannot enforce.

    This is auxiliary developer tooling, not ChatGPT plugin execution code.
    Structural schema validation and GitHub HEAD verification are separate.
    """
    if not isinstance(checkpoint, dict):
        raise ValueError("Checkpoint must be an object")
    # Legacy partial checkpoints are accepted, but explicit identity must be valid.
    if "version" in checkpoint and (type(checkpoint["version"]) is not int or checkpoint["version"] != 1):
        raise ValueError("Unsupported checkpoint version")
    for field, pattern in (("repository", r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+"),
                           ("head", r"[a-f0-9]{40}")):
        if field in checkpoint and (not isinstance(checkpoint[field], str) or
                                    not re.fullmatch(pattern, checkpoint[field])):
            raise ValueError(f"Invalid checkpoint {field}")
    if "repository" in checkpoint and any(part in (".", "..") for part in checkpoint["repository"].split("/")):
        raise ValueError("Invalid checkpoint repository")
    if "branch" in checkpoint:
        validate_branch_name(checkpoint["branch"])
    if "sessionId" in checkpoint:
        validate_session_id(checkpoint["sessionId"])
    tasks = checkpoint.get("tasks")
    validate_dependencies(tasks)
    task_by_id = {task["id"]: task for task in tasks}
    active_count = 0
    operation_keys = set()
    revision = checkpoint.get("checkpointRevision", 0)
    if type(revision) is not int or revision < 0:
        raise ValueError("checkpointRevision must be a non-negative integer")
    for task in tasks:
        if "externalDependsOn" in task:
            external = task["externalDependsOn"]
            if not isinstance(external, list) or any(
                    not isinstance(dep, str) or not re.fullmatch(
                        r"[a-z0-9_.-]+/[a-z0-9_.-]+#[^#]+", dep) or
                    not _identity(dep.split("#", 1)[1]) or
                    any(part in (".", "..") for part in dep.split("#", 1)[0].split("/"))
                    for dep in external):
                raise ValueError("Invalid external dependencies")
            if len(external) != len(set(external)):
                raise ValueError("Duplicate external dependency")
            repository = checkpoint.get("repository")
            if repository and any(dep.startswith(repository.lower() + "#") for dep in external):
                raise ValueError("Local dependency cannot be external")
        for field, minimum in (("priority", 0), ("impact", 0), ("effort", 1)):
            if field in task and (type(task[field]) is not int or not minimum <= task[field] <= 100):
                raise ValueError(f"Invalid task {field}")
        key = task.get("operationKey")
        if "operationKey" in task:
            if not _identity(key):
                raise ValueError("Invalid operationKey")
            if key in operation_keys:
                raise ValueError("Duplicate operationKey")
            operation_keys.add(key)
        if "attempts" in task and (type(task["attempts"]) is not int or task["attempts"] < 0):
            raise ValueError("attempts must be a non-negative integer")
        if "commitSha" in task and (
            not isinstance(task["commitSha"], str) or
            not re.fullmatch(r"[a-f0-9]{40}", task["commitSha"])
        ):
            raise ValueError("commitSha must be a 40-character lowercase Git SHA")
        state = task.get("state")
        if not isinstance(state, str) or state not in {"READY", "ACTIVE", "VERIFY", "DONE", "BLOCKED"}:
            raise ValueError("Unknown task state")
        if state == "ACTIVE":
            active_count += 1
            if active_count > 1:
                raise ValueError("Only one task may be ACTIVE")
        acceptance = task.get("acceptance")
        evidence = task.get("evidence")
        if not isinstance(acceptance, list) or not acceptance or any(
            not isinstance(item, str) or not item.strip() for item in acceptance
        ):
            raise ValueError("Acceptance must contain non-empty criteria")
        if not isinstance(evidence, list) or any(
            not isinstance(item, str) or not item.strip() for item in evidence
        ):
            raise ValueError("Evidence must contain non-empty strings")
        if state == "DONE":
            if len(evidence) < len(acceptance):
                raise ValueError("DONE needs evidence for every acceptance criterion")
            if len(evidence) != len(set(evidence)):
                raise ValueError("DONE needs distinct evidence entries")
        if state in {"ACTIVE", "VERIFY", "DONE"}:
            for dep in task["dependsOn"]:
                if task_by_id[dep].get("state") != "DONE":
                    raise ValueError(f"{state} task depends on unfinished task: {dep}")
    if "timeBudget" in checkpoint:
        validate_budget(checkpoint["timeBudget"])
    if "retryAfter" in checkpoint:
        validate_retry_after(checkpoint["retryAfter"])
    validate_profile_state(checkpoint)
    adaptation = checkpoint.get("adaptation")
    if "adaptation" in checkpoint:
        if not isinstance(adaptation, dict):
            raise ValueError("Adaptation must be an object")
        fields = {"target", "verifiedUnits", "regressions", "interventions",
                  "overloaded", "externalFailure", "nextTarget", "reason"}
        if set(adaptation) != fields:
            raise ValueError("Adaptation needs complete recorded outcome")
        expected, reason = next_adaptive_target(
            adaptation["target"], adaptation["verifiedUnits"],
            adaptation["regressions"], adaptation["interventions"],
            adaptation["overloaded"], adaptation["externalFailure"])
        if type(adaptation["nextTarget"]) is not int or adaptation["nextTarget"] != expected:
            raise ValueError("Next target does not match verified outcome")
        if adaptation["reason"] != reason:
            raise ValueError("Adaptation reason does not match verified outcome")
    return True

def restored_target(checkpoint):
    """Restore the verified target, or the 24-unit default."""
    validate_checkpoint(checkpoint)
    adaptation = checkpoint.get("adaptation")
    return adaptation["nextTarget"] if adaptation is not None else 24


def advance_revision(checkpoint, expected_revision):
    """Produce a new snapshot; callers still must persist it using blob-SHA CAS."""
    validate_checkpoint(checkpoint)
    if type(expected_revision) is not int or expected_revision < 0:
        raise ValueError("Expected revision must be non-negative integer")
    current = checkpoint.get("checkpointRevision", 0)
    if current != expected_revision:
        raise ValueError("Stale checkpoint revision")
    updated = deepcopy(checkpoint)
    updated["checkpointRevision"] = current + 1
    return updated


def checkpoint_time_gate(checkpoint, observed_at):
    """Apply the saved deadline to an explicit clock reading before retry holds."""
    if observed_at is not None and "timeBudget" in checkpoint:
        state = observe_budget(checkpoint["timeBudget"], observed_at)["state"]
        if state != "RUNNING":
            return state
    if "retryAfter" in checkpoint:
        return observe_retry_after(checkpoint["retryAfter"], observed_at)
    return None


def plan_resume(checkpoint, observed_head=None, confirmed_operations=(), *, observed_at=None):
    """Return a safe next action without writing to GitHub.

    Confirmed operation keys MUST come from independently checked remote evidence.
    This planner never marks a task DONE or assumes exactly-once execution.
    """
    validate_checkpoint(checkpoint)
    hold = checkpoint_time_gate(checkpoint, observed_at)
    if hold is not None:
        return {"action": hold, "taskId": None}
    if checkpoint.get("head") is not None and observed_head is None:
        return {"action": "OBSERVE_HEAD", "taskId": None}
    if observed_head is not None:
        if not isinstance(observed_head, str) or not re.fullmatch(
                r"[a-f0-9]{40}", observed_head):
            raise ValueError("observed_head must be a 40-character Git SHA")
        if checkpoint.get("head") is not None and checkpoint["head"] != observed_head:
            return {"action": "RECONCILE_HEAD", "taskId": None}
    if not isinstance(confirmed_operations, (set, frozenset, list, tuple)) or any(
            not isinstance(key, str) or not key.strip() for key in confirmed_operations):
        raise ValueError("confirmed_operations must contain non-empty strings")
    confirmed = set(confirmed_operations)
    tasks = checkpoint["tasks"]
    for task in tasks:
        if task["state"] == "ACTIVE":
            return {"action": "RECONCILE_ACTIVE", "taskId": task["id"]}
    for task in tasks:
        if requires_verification(task):
            return {"action": "VERIFY_REMOTE", "taskId": task["id"]}
    done = {task["id"] for task in tasks if task["state"] == "DONE"}
    if confirmed:
        for task in tasks:
            if (task["state"] in {"READY", "BLOCKED"}
                    and task.get("operationKey") in confirmed
                    and set(task["dependsOn"]) <= done
                    and not task.get("externalDependsOn")):
                return {"action": "VERIFY_EXISTING", "taskId": task["id"]}
    for task in tasks:
        if (task["state"] == "READY"
                and task.get("attempts", 0) < MAX_OPERATION_ATTEMPTS
                and set(task["dependsOn"]) <= done
                and not task.get("externalDependsOn")):
            return {"action": "EXECUTE", "taskId": task["id"]}
    if len(done) == len(tasks):
        return {"action": "COMPLETE", "taskId": None}
    return {"action": "BLOCKED", "taskId": None}

def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_json_constant(value):
    raise ValueError(f"Nonfinite JSON constant: {value}")


def _finite_json_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("Nonfinite JSON number")
    return parsed


def _check_json_values(value, active):
    """Catch silent type conversions and strings that cannot be saved as UTF-8."""
    if isinstance(value, str):
        value.encode("utf-8")
        return
    if isinstance(value, tuple):
        raise ValueError("Checkpoint arrays must be lists")
    if not isinstance(value, (dict, list)):
        # json.dump checks unsupported scalars and nonfinite numbers.
        return
    identity = id(value)
    if identity in active:
        raise ValueError("Circular checkpoint value")
    active.add(identity)
    try:
        if isinstance(value, dict):
            for key, child in value.items():
                if not isinstance(key, str):
                    raise ValueError("Checkpoint object keys must be strings")
                key.encode("utf-8")
                _check_json_values(child, active)
        else:
            for child in value:
                _check_json_values(child, active)
    finally:
        active.remove(identity)


def load_checkpoint_file(path):
    """Read a regular, non-symlink snapshot in a trusted local directory."""
    if not hasattr(os, "O_NOFOLLOW"):
        raise RuntimeError("Safe checkpoint read unavailable")
    fd = os.open(Path(path), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Checkpoint must be a regular file")
        with os.fdopen(fd, "r", encoding="utf-8", closefd=False) as handle:
            checkpoint = json.load(handle, object_pairs_hook=_unique_json_object,
                                   parse_constant=_reject_json_constant,
                                   parse_float=_finite_json_float)
    finally:
        os.close(fd)
    _check_json_values(checkpoint, set())
    validate_checkpoint(checkpoint)
    return checkpoint


def validate_task_history(previous_tasks, current_tasks):
    """Preserve durable execution history between semantically validated snapshots."""
    # Prevent a restart from losing durable operation identity and attempts.
    updated_tasks = {task["id"]: task for task in current_tasks}
    for prior in previous_tasks:
        current = updated_tasks.get(prior["id"])
        if current is None:
            if has_execution_history(prior) or "operationKey" in prior:
                raise ValueError("Cannot remove task with execution evidence")
            continue
        if has_execution_history(prior):
            if current["acceptance"] != prior["acceptance"]:
                raise ValueError("Started task acceptance cannot change")
            if not same_dependencies(prior, current):
                raise ValueError("Started task dependencies cannot change")
            if not set(prior["evidence"]) <= set(current["evidence"]):
                raise ValueError("Execution evidence cannot be removed")
        if prior["state"] == "DONE":
            if current["state"] != "DONE":
                raise ValueError("Completed task cannot be requeued")
            if "commitSha" in prior and current.get("commitSha") != prior["commitSha"]:
                raise ValueError("Completed commit identity cannot change")
        if "commitSha" in prior:
            if current.get("commitSha") != prior["commitSha"]:
                raise ValueError("Observed commit identity cannot change")
            if current["state"] in {"READY", "ACTIVE"}:
                raise ValueError("Observed commit must be verified, not replayed")
        if "operationKey" in prior and current.get("operationKey") != prior["operationKey"]:
            raise ValueError("Existing operationKey cannot change")
        if ("attempts" in prior and ("attempts" not in current
                or current["attempts"] < prior["attempts"])):
            raise ValueError("Saved attempt counter cannot regress or disappear")


def validate_budget_history(previous, current):
    """Keep the original time window and clock progress across validated snapshots."""
    if "timeBudget" not in previous:
        return
    if "timeBudget" not in current:
        raise ValueError("Existing time budget cannot be removed")
    before, after = previous["timeBudget"], current["timeBudget"]
    if any(_instant(before[key]) != _instant(after[key])
           for key in ("startedAt", "deadlineAt")):
        raise ValueError("Existing time budget cannot be reset")
    if _instant(after["lastObservedAt"]) < _instant(before["lastObservedAt"]):
        raise ValueError("Saved clock observation cannot regress")


def save_checkpoint_file(checkpoint, path, expected_revision=None):
    """Persist and return a detached snapshot under the local writer lock.

    Callers sharing mutable inputs should synchronize changes while the initial
    copy is made. Later edits cannot alter the values validated and written.
    """
    path = Path(path)
    with exclusive_file_lock(path):
        return _save_checkpoint_locked(deepcopy(checkpoint), path, expected_revision)


def _save_checkpoint_locked(checkpoint, path, expected_revision):
    _check_json_values(checkpoint, set())
    validate_checkpoint(checkpoint)
    if expected_revision is not None and (
        type(expected_revision) is not int or expected_revision < 0
    ):
        raise ValueError("Invalid expected revision")
    path = Path(path)
    if path.exists():
        previous = load_checkpoint_file(path)
        for field in ("version", "repository", "branch", "sessionId"):
            if previous.get(field) != checkpoint.get(field):
                raise ValueError(f"Checkpoint identity changed: {field}")
        validate_budget_history(previous, checkpoint)
        validate_retry_history(previous.get("retryAfter"), checkpoint.get("retryAfter"))
        validate_task_history(previous["tasks"], checkpoint["tasks"])
        validate_profile_history(previous, checkpoint)
        if expected_revision is None:
            raise ValueError("An existing checkpoint needs expected_revision")
        current = previous.get("checkpointRevision", 0)
        if current != expected_revision:
            raise ValueError("Stale checkpoint revision")
        if checkpoint.get("checkpointRevision", 0) != current + 1:
            raise ValueError("Checkpoint revision must increase by one")
    else:
        if expected_revision not in (None, 0) or checkpoint.get("checkpointRevision", 0) != 0:
            raise ValueError("New checkpoint must begin at revision zero")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as handle:
            temporary = Path(handle.name)
            json.dump(checkpoint, handle, ensure_ascii=False, indent=2, sort_keys=True,
                      allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        # A durable file alone does not guarantee persistence of the rename
        # after power loss. Keep the CAS lock until the directory is synced.
        # If this fails after replace, the outcome must be reconciled, not
        # retried as if the previous revision were still authoritative.
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
    return checkpoint


def record_retry_after(checkpoint, *, observed_at, delay_seconds, evidence_id, expected_revision):
    """Prepare a revised checkpoint from actual provider Retry-After evidence.

    Persist in an authorized local store before further GitHub calls; the
    embargo itself may prohibit storing it remotely. This helper performs no
    clock observation, I/O, retry, or authorization.
    """
    updated = advance_revision(checkpoint, expected_revision)
    hold = make_retry_after(observed_at, delay_seconds, evidence_id)
    validate_retry_history(checkpoint.get("retryAfter"), hold)
    updated["retryAfter"] = hold
    validate_checkpoint(updated)
    return updated
