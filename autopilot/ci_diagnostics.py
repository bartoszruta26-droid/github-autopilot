"""Evidence-bound CI diagnosis and advisory repair planning (original code).

The caller must independently verify workflow identity, pagination, permissions
and any failure cause from actual observations. No network or execution.
"""
import re
from autopilot.time_budget import _instant

PENDING = {"queued", "in_progress", "pending", "requested", "waiting"}
VALID_JOB_STATES = PENDING | {"completed"}
CONCLUSIONS = {"success", "failure", "cancelled", "skipped", "timed_out",
               "neutral", "action_required", "startup_failure", "stale"}
CAUSES = {None, "TEST_FAILURE", "BUILD_FAILURE", "INFRASTRUCTURE"}
STATES = {"MISSING", "STALE", "WAITING", "INCOMPLETE", "PASS",
          "UNKNOWN_FAILURE", "CODE_FAILURE", "INFRA_FAILURE", "INTERRUPTED"}


def _sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{40}", value):
        raise ValueError("Expected full commit SHA")


_IDENTITY_CONTROL_CHAR = re.compile(r"[\x00-\x1f\x7f]")


def _identity(value):
    return (isinstance(value, str) and bool(value.strip())
            and _IDENTITY_CONTROL_CHAR.search(value) is None)


def _positive(value):
    if type(value) is not int or value < 1:
        raise ValueError("Expected positive identity")
    return value


def _status(row):
    if not isinstance(row, dict):
        raise ValueError("Expected CI observation")
    state, outcome = row.get("status"), row.get("conclusion")
    if (not isinstance(state, str) or state not in VALID_JOB_STATES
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
    required_names = set(required_jobs)
    required_by_name = {}
    seen = set()
    all_jobs_terminal = True
    for job in jobs:
        js, jc = _status(job)
        jid = _positive(job.get("id"))
        if (type(job.get("run_id")) is not int or job["run_id"] != result["runId"]
                or type(job.get("run_attempt")) is not int
                or job["run_attempt"] != result["runAttempt"]
                or job.get("head_sha") != expected_head):
            return finish("INCOMPLETE", "JOB_PROVENANCE_UNCONFIRMED")
        name = job.get("name")
        if not _identity(name):
            raise ValueError("Invalid job identity")
        if jid in seen:
            if not jobs_complete:
                return finish("INCOMPLETE", "JOB_LIST_INCOMPLETE")
            raise ValueError("Invalid job identity")
        seen.add(jid)
        if js != "completed" or jc is None:
            all_jobs_terminal = False
        # Provenance and terminal state still apply to every observation.
        # Only required identities and conclusions need to be retained.
        if name in required_names:
            # A second occurrence makes the name ambiguous permanently.
            # Do not keep accumulating job details for that name.
            required_by_name[name] = (
                None if name in required_by_name else (jid, jc)
            )
    if outcome in {"cancelled", "timed_out", "stale"}:
        return finish("INTERRUPTED", "RUN_INTERRUPTED")
    if not jobs_complete:
        return finish("INCOMPLETE", "JOB_LIST_INCOMPLETE")
    if not all_jobs_terminal:
        return finish("INCOMPLETE", "INCONSISTENT_JOB_OBSERVATIONS")
    if outcome == "success" and failure_cause is not None:
        return finish("INCOMPLETE", "INCONSISTENT_FAILURE_CAUSE")
    # A completed startup_failure may never create jobs. A complete empty
    # inventory proves no jobs started, not the underlying cause. Do not
    # misclassify it as a code failure or infer infrastructure without evidence.
    if outcome == "startup_failure" and not seen:
        if failure_cause == "INFRASTRUCTURE":
            return finish("INFRA_FAILURE", "OBSERVED_STARTUP_INFRASTRUCTURE_FAILURE")
        return finish("UNKNOWN_FAILURE", "STARTUP_FAILED_BEFORE_JOBS")
    required = [required_by_name.get(name) for name in required_jobs]
    if any(row is None for row in required):
        return finish("INCOMPLETE", "REQUIRED_JOB_MISSING_OR_AMBIGUOUS")
    result["requiredJobIds"] = [row[0] for row in required]
    if outcome == "success":
        if all(jc == "success" for _, jc in required):
            return finish("PASS", "REQUIRED_JOBS_PASSED")
        return finish("INCOMPLETE", "REQUIRED_JOB_NOT_SUCCESSFUL")
    if outcome in {"failure", "startup_failure"}:
        if failure_cause == "INFRASTRUCTURE":
            return finish("INFRA_FAILURE", "OBSERVED_INFRASTRUCTURE_FAILURE")
        if failure_cause in {"TEST_FAILURE", "BUILD_FAILURE"} and any(
                jc == "failure" for _, jc in required):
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
    elif retries >= 3:
        action = "REVIEW_BLOCKER"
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
    passed_job_ids = set()
    for identity in sorted(requirements):
        pagination_reason = None
        observation = observations.get(identity)
        if observation is None:
            diagnosis = diagnose_ci(expected_head, None, [],
                                    required_jobs=requirements[identity])
        else:
            if not isinstance(observation, dict):
                raise ValueError("Expected workflow observation")
            has_after = "runAfter" in observation
            after = observation.get("runAfter")
            keys = set(observation) - {"failureCause", "runAfter"}
            if keys == {"run", "jobPages", "pageSize"}:
                listing = assemble_job_pages(observation["jobPages"],
                                             page_size=observation["pageSize"])
                pagination_reason = listing["reason"]
                observation = {"run": observation["run"], "jobs": listing["jobs"],
                               "jobsComplete": listing["jobsComplete"],
                               "failureCause": observation.get("failureCause")}
            elif keys != {"run", "jobs", "jobsComplete"}:
                raise ValueError("Expected run and unambiguous pagination evidence")
            run = observation["run"]
            if run is not None and not isinstance(run, dict):
                raise ValueError("Expected workflow run observation")
            if type(observation["jobsComplete"]) is not bool:
                raise ValueError("Expected explicit pagination flag")
            if has_after:
                if not isinstance(run, dict) or not isinstance(after, dict):
                    raise ValueError("Expected paired run observations")
                for snapshot in (run, after):
                    _positive(snapshot.get("id"))
                    _positive(snapshot.get("workflow_id"))
                    _positive(snapshot.get("run_attempt"))
                    _sha(snapshot.get("head_sha"))
                    _status(snapshot)
                fields = ("id", "workflow_id", "head_sha", "run_attempt",
                          "status", "conclusion")
                fields_changed = any(run.get(key) != after.get(key) for key in fields)
                # Compare the actual offset-aware instants, not their spelling.
                # If either timestamp is invalid, report uncertainty unless a
                # change to another observed run field already proves a race.
                timestamps_valid = False
                time_changed = False
                if not fields_changed:
                    try:
                        before_value = run.get("updated_at")
                        after_value = after.get("updated_at")
                        before = _instant(before_value)
                        # Identical plain API strings need only one parse,
                        # but equality does not bypass validation of either value.
                        after_time = (before if type(before_value) is str
                                      and type(after_value) is str and before_value == after_value
                                      else _instant(after_value))
                    except ValueError:
                        pass
                    else:
                        timestamps_valid = True
                        time_changed = before != after_time
                if fields_changed or time_changed:
                    results.append({"workflowId": identity, "headSha": expected_head,
                        "state": "INCOMPLETE", "reason": "RUN_CHANGED_DURING_OBSERVATION",
                        "runId": run["id"], "runAttempt": run["run_attempt"],
                        "requiredJobIds": []})
                    continue
                # Equality of two missing or malformed timestamps cannot
                # establish a stable snapshot. Preserve the legacy contract
                # only when runAfter was not supplied at all.
                if not timestamps_valid:
                    results.append({"workflowId": identity, "headSha": expected_head,
                        "state": "INCOMPLETE", "reason": "RUN_SNAPSHOT_TIMESTAMP_UNCONFIRMED",
                        "runId": run["id"], "runAttempt": run["run_attempt"],
                        "requiredJobIds": []})
                    continue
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
                if (pagination_reason is not None
                        and diagnosis["reason"] == "JOB_LIST_INCOMPLETE"):
                    diagnosis["reason"] = pagination_reason
                rid = diagnosis["runId"]
                if rid is not None:
                    if rid in run_ids:
                        raise ValueError("Duplicate run across workflow requirements")
                    run_ids.add(rid)
                # PASS requires validated provenance for every supplied job.
                # Even an optional job cannot belong to two separate runs.
                if diagnosis["state"] == "PASS":
                    ids = {job["id"] for job in observation["jobs"]}
                    if ids & passed_job_ids:
                        raise ValueError("Duplicate job across workflow requirements")
                    passed_job_ids.update(ids)
        results.append({"workflowId": identity, **diagnosis})
    return {"headSha": expected_head, "allRequiredPassed":
            all(row["state"] == "PASS" for row in results), "workflows": results}


def assemble_job_pages(pages, *, page_size):
    """Check completeness of one run-attempt job listing from observed API pages.

    Each item contains its requested page number and the response's total_count
    and jobs. Page and page_size are the request parameters, not inferred
    from the response. Caller observes the actual endpoint and latest attempt.
    """
    if type(page_size) is not int or not 1 <= page_size <= 100:
        raise ValueError("Invalid job page size")
    if not isinstance(pages, (list, tuple)):
        raise ValueError("Expected ordered page observations")
    if not pages:
        return {"jobs": [], "jobsComplete": False, "reason": "NO_JOB_PAGES"}
    by_page = {}
    page_positions = {}
    totals = set()
    for position, page in enumerate(pages, start=1):
        field = f"page observation {position}"
        if not isinstance(page, dict) or set(page) != {"page", "total_count", "jobs"}:
            raise ValueError(f"Invalid page observation (observation {position})")
        try:
            number = _positive(page["page"])
        except ValueError:
            raise ValueError(f"Invalid page number ({field})") from None
        total = page["total_count"]
        if type(total) is not int or total < 0:
            raise ValueError(f"Invalid job total ({field})")
        if not isinstance(page["jobs"], list):
            raise ValueError(f"Expected job list ({field})")
        if number in by_page:
            raise ValueError(f"Duplicate page (observations {page_positions[number]} and {position})")
        if len(page["jobs"]) > page_size:
            raise ValueError(f"Job page exceeds requested size ({field})")
        by_page[number] = page["jobs"]
        page_positions[number] = position
        totals.add(total)
    rows = [job for number in sorted(by_page) for job in by_page[number]]
    def result(complete, reason):
        return {"jobs": rows, "jobsComplete": complete, "reason": reason}
    if len(totals) != 1:
        return result(False, "JOB_TOTAL_CHANGED")
    total = next(iter(totals))
    last = max(1, (total + page_size - 1) // page_size)
    # Compare counts and actual observed keys without allocating by remote total.
    if len(by_page) != last or min(by_page) != 1 or max(by_page) != last:
        return result(False, "JOB_PAGES_MISSING_OR_EXTRA")
    for number, jobs in by_page.items():
        expected = min(page_size, max(0, total - (number - 1) * page_size))
        if len(jobs) != expected:
            return result(False, "JOB_PAGE_LENGTH_MISMATCH")
    ids = set()
    for number in sorted(by_page):
        for row, job in enumerate(by_page[number], start=1):
            location = f"page {number}, row {row}"
            if not isinstance(job, dict):
                raise ValueError(f"Expected job observation ({location})")
            try:
                identity = _positive(job.get("id"))
            except ValueError:
                raise ValueError(f"Invalid job id ({location})") from None
            if identity in ids:
                return result(False, "DUPLICATE_JOB_ACROSS_PAGES")
            ids.add(identity)
    return result(True, "JOB_PAGES_COMPLETE")
