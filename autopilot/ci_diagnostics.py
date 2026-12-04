"""Evidence-bound CI diagnosis and advisory repair planning (original code).

The caller must independently verify workflow identity, pagination, permissions
and any failure cause from actual observations. No network or execution.
"""
import re

PENDING = {"queued", "in_progress", "pending", "requested", "waiting"}
CONCLUSIONS = {"success", "failure", "cancelled", "skipped", "timed_out",
               "neutral", "action_required", "startup_failure", "stale"}
CAUSES = {None, "TEST_FAILURE", "BUILD_FAILURE", "INFRASTRUCTURE"}
STATES = {"MISSING", "STALE", "WAITING", "INCOMPLETE", "PASS",
          "UNKNOWN_FAILURE", "CODE_FAILURE", "INFRA_FAILURE", "INTERRUPTED"}


def _sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{40}", value):
        raise ValueError("Expected full commit SHA")


def _identity(value):
    return (isinstance(value, str) and bool(value.strip())
            and not any(ord(ch) < 32 or ord(ch) == 127 for ch in value))


def _positive(value):
    if type(value) is not int or value < 1:
        raise ValueError("Expected positive identity")
    return value


def _status(row):
    if not isinstance(row, dict):
        raise ValueError("Expected CI observation")
    state, outcome = row.get("status"), row.get("conclusion")
    if (not isinstance(state, str) or state not in PENDING | {"completed"}
            or (outcome is not None and
                (not isinstance(outcome, str) or outcome not in CONCLUSIONS))):
        raise ValueError("Invalid CI observation")
    return state, outcome


def diagnose_ci(expected_head, run, jobs, *, required_jobs, jobs_complete=True,
                failure_cause=None):
    """Classify a single verified workflow attempt, never infer a root cause."""
    _sha(expected_head)
    if (not isinstance(required_jobs, (list, tuple)) or not required_jobs
            or any(not _identity(n) for n in required_jobs)
            or len(set(required_jobs)) != len(required_jobs)):
        raise ValueError("Expected unique required job names")
    if (type(jobs_complete) is not bool
            or (failure_cause is not None and not isinstance(failure_cause, str))
            or failure_cause not in CAUSES):
        raise ValueError("Invalid evidence flags")
    if not isinstance(jobs, (list, tuple)):
        raise ValueError("Expected job observations")
    result = {"headSha": expected_head, "runId": None, "runAttempt": None,
              "requiredJobIds": []}
    def finish(state, reason):
        return {**result, "state": state, "reason": reason}
    if run is None:
        return finish("MISSING", "NO_OBSERVED_RUN")
    state, outcome = _status(run)
    actual_head = run.get("head_sha")
    _sha(actual_head)
    result["runId"] = _positive(run.get("id"))
    result["runAttempt"] = _positive(run.get("run_attempt"))
    if actual_head != expected_head:
        return finish("STALE", "HEAD_MISMATCH")
    if state in PENDING:
        return finish("WAITING", "RUN_PENDING") if outcome is None else finish("INCOMPLETE", "INCONSISTENT_RUN")
    by_name = {}
    seen = set()
    for job in jobs:
        js, jc = _status(job)
        jid = _positive(job.get("id"))
        if (type(job.get("run_id")) is not int or job["run_id"] != result["runId"]
                or type(job.get("run_attempt")) is not int
                or job["run_attempt"] != result["runAttempt"]
                or job.get("head_sha") != expected_head):
            return finish("INCOMPLETE", "JOB_PROVENANCE_UNCONFIRMED")
        name = job.get("name")
        if not _identity(name) or jid in seen:
            raise ValueError("Invalid job identity")
        seen.add(jid)
        by_name.setdefault(name, []).append((jid, js, jc))
    if outcome in {"cancelled", "timed_out", "stale"}:
        return finish("INTERRUPTED", "RUN_INTERRUPTED")
    if not jobs_complete:
        return finish("INCOMPLETE", "JOB_LIST_INCOMPLETE")
    if any(js != "completed" or jc is None
           for rows in by_name.values() for _, js, jc in rows):
        return finish("INCOMPLETE", "INCONSISTENT_JOB_OBSERVATIONS")
    if outcome == "success" and failure_cause is not None:
        return finish("INCOMPLETE", "INCONSISTENT_FAILURE_CAUSE")
    if any(len(by_name.get(name, [])) != 1 for name in required_jobs):
        return finish("INCOMPLETE", "REQUIRED_JOB_MISSING_OR_AMBIGUOUS")
    required = [by_name[name][0] for name in required_jobs]
    result["requiredJobIds"] = [row[0] for row in required]
    if any(js != "completed" or jc is None for _, js, jc in required):
        return finish("INCOMPLETE", "REQUIRED_JOB_NOT_COMPLETE")
    if outcome == "success":
        if all(jc == "success" for _, _, jc in required):
            return finish("PASS", "REQUIRED_JOBS_PASSED")
        return finish("INCOMPLETE", "REQUIRED_JOB_NOT_SUCCESSFUL")
    if outcome in {"failure", "startup_failure"}:
        if failure_cause == "INFRASTRUCTURE":
            return finish("INFRA_FAILURE", "OBSERVED_INFRASTRUCTURE_FAILURE")
        if failure_cause in {"TEST_FAILURE", "BUILD_FAILURE"} and any(
                jc == "failure" for _, _, jc in required):
            return finish("CODE_FAILURE", "OBSERVED_TEST_OR_BUILD_FAILURE")
        return finish("UNKNOWN_FAILURE", "ROOT_CAUSE_UNCONFIRMED")
    return finish("INCOMPLETE", "RUN_NOT_SUCCESSFUL")


def plan_repair(diagnosis, *, authorized=False, reproduced=False,
                scope_confirmed=False, retries=0, no_progress=0):
    """Select one next action; no automatic authorization, retry or code edit."""
    if (not isinstance(diagnosis, dict) or not isinstance(diagnosis.get("state"), str)
            or diagnosis["state"] not in STATES):
        raise ValueError("Invalid diagnosis")
    if any(type(x) is not bool for x in (authorized, reproduced, scope_confirmed)):
        raise ValueError("Expected boolean observations")
    if any(type(n) is not int or n < 0 for n in (retries, no_progress)):
        raise ValueError("Invalid attempt counters")
    state = diagnosis["state"]
    if state == "PASS":
        action = "VERIFY_ACCEPTANCE"
    elif state == "WAITING":
        action = "WAIT_VERIFY"
    elif state in {"MISSING", "STALE", "INCOMPLETE", "UNKNOWN_FAILURE", "INTERRUPTED"}:
        action = "INSPECT"
    elif not authorized:
        action = "BLOCKED"
    elif no_progress >= 3:
        action = "CHANGE_STRATEGY"
    elif state == "INFRA_FAILURE":
        action = "RETRY_CI" if retries < 2 else "REVIEW_BLOCKER"
    elif not scope_confirmed and reproduced:
        action = "REVIEW_SCOPE"
    elif not reproduced:
        action = "REPRODUCE"
    else:
        action = "FIX_CODE"
    return {"action": action, "state": state}


def diagnose_required_workflows(expected_head, *, requirements, observations):
    """Aggregate complete, independently observed workflow attempts.

    requirements maps trusted workflow IDs to required job names.
    observations maps those IDs to explicit run, jobs and pagination evidence.
    The caller must determine requirements from the actual project rules and
    observe the latest applicable attempt. This helper performs no network IO.
    """
    _sha(expected_head)
    if not isinstance(requirements, dict) or not requirements:
        raise ValueError("Expected nonempty workflow requirements")
    if not isinstance(observations, dict):
        raise ValueError("Expected explicit workflow observations")
    for identity, names in requirements.items():
        _positive(identity)
        if (not isinstance(names, (list, tuple)) or not names
                or any(not _identity(name) for name in names)
                or len(set(names)) != len(names)):
            raise ValueError("Expected unique required job names per workflow")
    for identity in observations:
        _positive(identity)
        if identity not in requirements:
            raise ValueError("Observation outside required workflow scope")

    results = []
    run_ids = set()
    for identity in sorted(requirements):
        observation = observations.get(identity)
        if observation is None:
            diagnosis = diagnose_ci(expected_head, None, [],
                                    required_jobs=requirements[identity])
        else:
            if (not isinstance(observation, dict)
                    or set(observation) - {"run", "jobs", "jobsComplete", "failureCause"}
                    or not {"run", "jobs", "jobsComplete"} <= set(observation)):
                raise ValueError("Expected run, jobs and explicit pagination evidence")
            run = observation["run"]
            if run is not None and not isinstance(run, dict):
                raise ValueError("Expected workflow run observation")
            if type(observation["jobsComplete"]) is not bool:
                raise ValueError("Expected explicit pagination flag")
            if run is not None and (type(run.get("workflow_id")) is not int
                                   or run["workflow_id"] != identity):
                diagnosis = {"headSha": expected_head, "state": "INCOMPLETE",
                             "reason": "WORKFLOW_IDENTITY_UNCONFIRMED",
                             "runId": None, "runAttempt": None, "requiredJobIds": []}
            else:
                diagnosis = diagnose_ci(expected_head, run, observation["jobs"],
                                        required_jobs=requirements[identity],
                                        jobs_complete=observation["jobsComplete"],
                                        failure_cause=observation.get("failureCause"))
                rid = diagnosis["runId"]
                if rid is not None:
                    if rid in run_ids:
                        raise ValueError("Duplicate run across workflow requirements")
                    run_ids.add(rid)
        results.append({"workflowId": identity, **diagnosis})
    return {"headSha": expected_head, "allRequiredPassed":
            all(row["state"] == "PASS" for row in results), "workflows": results}
