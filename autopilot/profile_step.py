"""One durable, advisory DEFAULT-PROFILE-V2 selection step.

No execution or external mutations occur here. The caller must independently
verify the observed HEAD, counts and task outcomes and use the same checkpoint
namespace. The CAS write prevents two cooperating selectors from overwriting
one another; it is not an executor claim or a remote lock.
"""
from copy import deepcopy
from autopilot.checkpoint import load_checkpoint_file, save_checkpoint_file, advance_revision
from autopilot.profile_pass import (plan_profile_pass, DEFAULT_VERSIONS, DEFAULT_WORKS,
                                    DEFAULT_TASKS, DEFAULT_COMMITS)


def select_profile_step(path, *, roadmap, repair_ids, observed_head, observed_at,
                        commit_counts=None, versions=None, works=None, tasks=None,
                        commits=None, blocked_tasks=(), confirmed_operations=(),
                        stop_before_pass=None):
    cp = load_checkpoint_file(path)
    revision = cp.get("checkpointRevision", 0)
    prior = cp.get("profilePass")
    if prior is not None:
        if (not isinstance(prior, dict)
                or set(prior) != {"passNumber", "passWindow", "commitCounts"}
                or type(prior["passNumber"]) is not int or prior["passNumber"] < 1
                or not isinstance(prior["commitCounts"], dict)):
            raise ValueError("Invalid persisted profile state")
        number = prior["passNumber"]
        window = prior["passWindow"]
        before = prior["commitCounts"]
    else:
        number, window, before = 1, None, {}
    if stop_before_pass is not None and (type(stop_before_pass) is not int
            or not 2 <= stop_before_pass <= 1000001):
        raise ValueError("Invalid absolute pass boundary")
    # Omitted bounds inherit an existing window; explicit conflicting bounds
    # are still rejected by the immutable scope check in plan_profile_pass.
    defaults = window["scope"]["bounds"] if window is not None else (
        DEFAULT_VERSIONS, DEFAULT_WORKS, DEFAULT_TASKS, DEFAULT_COMMITS)
    versions, works, tasks, commits = (
        default if value is None else value
        for value, default in zip((versions, works, tasks, commits), defaults))
    counts = dict(before) if commit_counts is None else deepcopy(commit_counts)
    ids = {row["id"] for row in cp["tasks"]}
    for values in (before, counts):
        if (not isinstance(values, dict) or any(
                key not in ids or type(value) is not int or value < 0
                for key, value in values.items())):
            raise ValueError("Invalid observed commit counts")
    if any(counts.get(key, 0) < value for key, value in before.items()):
        raise ValueError("Observed commit counts cannot regress within a pass")
    decision = plan_profile_pass(cp, roadmap=roadmap, repair_ids=repair_ids,
        pass_number=number, observed_head=observed_head, observed_at=observed_at,
        commit_counts=counts, versions=versions, works=works, tasks=tasks,
        commits=commits, blocked_tasks=blocked_tasks,
        confirmed_operations=confirmed_operations, pass_window=window)
    # Do not open a new development window beyond the invocation's bound.
    # Reconciliation, verification and clock gates retain priority.
    if (stop_before_pass is not None and number >= stop_before_pass
            and decision["action"] in {"EXECUTE", "NEXT_PASS", "REVIEW_BATCH_BLOCKERS"}):
        return {**decision, "action": "PASS_LIMIT", "terminal": True,
                "selectedTaskIds": [], "taskId": None, "nextPassNumber": None,
                "versionTargets": [], "passWindow": window,
                "commitTimeoutSeconds": 0}
    if decision["action"] in {"OBSERVE_CLOCK", "CLOCK_REGRESSED", "OBSERVE_HEAD", "RECONCILE_HEAD"}:
        return decision
    updated = advance_revision(cp, revision)
    updated["timeBudget"] = decision["budget"]
    if decision["action"] == "NEXT_PASS":
        # The next window is selected at the next fresh observation; counts
        # are per-pass and reset only at this explicitly recorded transition.
        updated["profilePass"] = {"passNumber": decision["nextPassNumber"],
                                  "passWindow": None, "commitCounts": {}}
    else:
        updated["profilePass"] = {"passNumber": number,
                                  "passWindow": decision["passWindow"],
                                  "commitCounts": counts}
    # A pass may reach its cap in this very observation; record counts in
    # the current pass before a separate CAS can advance it.
    if decision["action"] == "NEXT_PASS" and window is not None and counts != before:
        updated["profilePass"] = {"passNumber": number, "passWindow": window,
                                  "commitCounts": counts}
        save_checkpoint_file(updated, path, expected_revision=revision)
        return {**decision, "action": "RECHECK_PASS", "nextPassNumber": None,
                "checkpointRevision": updated["checkpointRevision"]}
    if decision["action"] == "NEXT_PASS" and window is None:
        # Persist an empty repair/development window first; its next transition
        # can then be checked against durable membership.
        updated["profilePass"] = {"passNumber": number, "passWindow": decision["passWindow"],
                                  "commitCounts": counts}
        save_checkpoint_file(updated, path, expected_revision=revision)
        return {**decision, "action": "RECHECK_PASS", "nextPassNumber": None,
                "checkpointRevision": updated["checkpointRevision"]}
    save_checkpoint_file(updated, path, expected_revision=revision)
    return {**decision, "checkpointRevision": updated["checkpointRevision"]}
