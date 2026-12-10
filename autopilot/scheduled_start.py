"""Plan the next scheduled/delegated startup operation from observed facts.

This is not a host activation API. All observations and authorization must
come from the executor. DIRECT_GITHUB is independent work, not AutoPilot.
"""
from autopilot.bootstrap import bootstrap_mode, _VERSION, _SHA
from autopilot.checkpoint import MAX_OPERATION_ATTEMPTS

_SOURCE = "bartoszruta26-droid/github-autopilot"
_MANIFEST = "chatgpt-plugin/plugin.json"
_SKILL = "chatgpt-plugin/skills/github-batch-operator/SKILL.md"


def scheduled_start_plan(*, github_available, repo_access, native_version=None,
                         fallback_authorized=False, fallback_attempted=False,
                         fallback_version=None, fallback_sha=None,
                         direct_authorized=False, direct_scope_complete=False,
                         target_read=False, target_read_authorized=False,
                         direct_first=False):
    """Choose one next operation; never infer installation or access.

    repo_access=True means confirmed access for the requested operation.
    False stops dependent work; None means not yet observed. Only an explicitly
    authorized read-only access probe may resolve None; no write is permitted.
    fallback_attempted records a completed actual source read attempt, not a
    text mention or a catalog check. target_read means actual HEAD and target
    state were read; it is not evidence of a write.
    direct_first is an explicitly selected execution-first policy, not a
    grant of authorization. It skips a not-yet-attempted fallback only for
    an independently authorized, complete scope. Verified NATIVE/FALLBACK
    remain preferred when available.
    """
    for flag in (github_available, fallback_authorized,
                 fallback_attempted, direct_authorized, direct_scope_complete,
                 target_read, target_read_authorized, direct_first):
        if type(flag) is not bool:
            raise ValueError("Expected explicit boolean observations")
    if repo_access is not None and type(repo_access) is not bool:
        raise ValueError("Invalid repository access observation")
    # Verified native instructions do not depend on deferred fallback evidence.
    if native_version is not None:
        fallback_version = fallback_sha = None
    if (fallback_version is not None or fallback_sha is not None) and not fallback_attempted:
        raise ValueError("Fallback evidence requires an actual source read")
    base = bootstrap_mode(native_version=native_version, fallback_version=fallback_version,
             fallback_sha=fallback_sha, github_available=github_available,
             repo_access=repo_access is True, fallback_authorized=fallback_authorized)
    if (github_available and repo_access is None and target_read_authorized):
        return {**base, "mode": "PENDING", "reason": "ACCESS_NOT_OBSERVED",
                "nextAction": "CHECK_TARGET_ACCESS"}
    if base["reason"] in ("GITHUB_UNAVAILABLE", "REPOSITORY_ACCESS_UNCONFIRMED"):
        return {**base, "nextAction": "STOP_DEPENDENT_WORK"}
    if base["mode"] == "BLOCKED":
        if fallback_authorized and not fallback_attempted and not (
                direct_first and direct_authorized and direct_scope_complete):
            return {**base, "mode": "PENDING", "nextAction": "READ_FALLBACK_SOURCE",
                    "sourceRepository": _SOURCE, "manifestPath": _MANIFEST,
                    "skillPath": _SKILL}
        if direct_authorized and direct_scope_complete:
            base = {"mode": "DIRECT_GITHUB", "reason": "INDEPENDENT_SCOPE_AUTHORIZED",
                    "version": None, "sourceSha": None}
        else:
            return {**base, "nextAction": "STOP_DEPENDENT_WORK"}
    return {**base, "nextAction": "EXECUTE_NEXT_TASK" if target_read else "READ_TARGET"}


def startup_completion(plan, *, target_read, verified_units, dependent_blocked=False):
    """Distinguish an initialization-only report from completed actual work."""
    if type(target_read) is not bool or type(dependent_blocked) is not bool:
        raise ValueError("Expected explicit observations")
    if type(verified_units) is not int or verified_units < 0:
        raise ValueError("Expected verified task count")
    if not isinstance(plan, dict) or plan.get("nextAction") not in (
            "STOP_DEPENDENT_WORK", "READ_FALLBACK_SOURCE", "READ_TARGET", "EXECUTE_NEXT_TASK",
            "CHECK_TARGET_ACCESS"):
        raise ValueError("Invalid startup plan")
    action, mode = plan["nextAction"], plan.get("mode")
    version, sha, reason = (plan.get(k) for k in ("version", "sourceSha", "reason"))
    version_valid = isinstance(version, str) and _VERSION.fullmatch(version) is not None
    sha_valid = isinstance(sha, str) and _SHA.fullmatch(sha) is not None
    if mode == "NATIVE":
        valid = version_valid and sha is None and reason == "SKILL_OBSERVED"
    elif mode == "FALLBACK":
        valid = version_valid and sha_valid and reason == "PINNED_SOURCE_OBSERVED"
    elif mode == "DIRECT_GITHUB":
        valid = version is None and sha is None and reason == "INDEPENDENT_SCOPE_AUTHORIZED"
    elif mode == "PENDING":
        valid = version is None and sha is None and (
            (action == "CHECK_TARGET_ACCESS" and reason == "ACCESS_NOT_OBSERVED")
            or (action == "READ_FALLBACK_SOURCE"
                and reason == "NO_VERIFIED_INSTRUCTION_SOURCE"
                and plan.get("sourceRepository") == _SOURCE
                and plan.get("manifestPath") == _MANIFEST
                and plan.get("skillPath") == _SKILL))
    elif mode == "BLOCKED":
        valid = version is None and sha is None and reason in (
            "GITHUB_UNAVAILABLE", "REPOSITORY_ACCESS_UNCONFIRMED",
            "NO_VERIFIED_INSTRUCTION_SOURCE")
    else:
        valid = False
    expected_modes = (("NATIVE", "FALLBACK", "DIRECT_GITHUB")
                      if action in ("READ_TARGET", "EXECUTE_NEXT_TASK")
                      else ("BLOCKED",) if action == "STOP_DEPENDENT_WORK"
                      else ("PENDING",))
    if (not valid or mode not in expected_modes
            or (action == "EXECUTE_NEXT_TASK" and not target_read)):
        raise ValueError("Inconsistent startup observations")
    if verified_units and (not target_read or action not in
                           ("READ_TARGET", "EXECUTE_NEXT_TASK")):
        raise ValueError("Cannot verify target work without executable startup and target evidence")
    if verified_units:
        return "WORK_VERIFIED"
    if dependent_blocked or plan["nextAction"] == "STOP_DEPENDENT_WORK":
        return "BLOCKED"
    if mode == "PENDING" or not target_read:
        return "INITIALIZATION_NOT_ADVANCED"
    return "NO_VERIFIED_WORK"


_EXECUTION_STAGES = ("metadata", "standard", "target", "content", "checked",
                     "write_attempted", "verified")


def execution_gate(*, stage, write_authorized, read_only, verified_units=0,
                   remaining_tasks=True, within_budget=True, dependent_blocked=False):
    """Classify a scheduled executor's actual progress, not host activation.

    Stage describes the current work unit, not an intended operation. A
    verified write requires readback and identity evidence; a verified audit
    requires substantive findings. A blocked or exhausted caller must report
    actual evidence. No flag grants authorization or forces host continuation.
    """
    if stage not in _EXECUTION_STAGES:
        raise ValueError("Invalid execution stage")
    for flag in (write_authorized, read_only, remaining_tasks, within_budget,
                 dependent_blocked):
        if type(flag) is not bool:
            raise ValueError("Expected explicit boolean observations")
    if type(verified_units) is not int or verified_units < 0:
        raise ValueError("Expected verified unit count")
    if read_only and stage == "write_attempted":
        raise ValueError("Write attempt is outside read-only scope")
    if stage == "verified" and verified_units == 0:
        raise ValueError("Verified stage requires verified work")
    if dependent_blocked:
        return {"nextAction": "REPORT_BLOCKED", "status": "BLOCKED"}
    if not within_budget:
        return {"nextAction": "REPORT_TIME_END",
                "status": "WORK_VERIFIED" if verified_units else "NO_VERIFIED_WORK"}
    if not read_only and not write_authorized:
        return {"nextAction": "REPORT_BLOCKED", "status": "WRITE_NOT_AUTHORIZED"}
    if stage == "verified":
        if remaining_tasks:
            return {"nextAction": "READ_TARGET_FILE", "status": "CONTINUE"}
        return {"nextAction": "REPORT_COMPLETE", "status": "WORK_VERIFIED"}
    actions = {"metadata": "READ_STANDARD", "standard": "READ_TARGET_FILE",
               "target": "PRODUCE_CONTENT", "content": "CHECK_CONTENT",
               "checked": "VERIFY_AUDIT_FINDINGS" if read_only else "ATTEMPT_WRITE",
               "write_attempted": "RECONCILE_WRITE"}
    return {"nextAction": actions[stage], "status": "CONTINUE"}


def operation_retry(*, stage, attempts, failure, authorized, within_budget=True,
                    effect="UNKNOWN", head_fresh=False, retry_after_seconds=None,
                    remaining_seconds=None):
    """Plan a retry from observed facts; never activate plugins or perform I/O.

    Attempts counts actual failed calls, not plans or @ mentions. A write's
    effect must be checked using real remote evidence. head_fresh means the
    authorized scope, current HEAD and affected blob have been rechecked.
    """
    if stage not in ("INITIALIZATION_READ", "TARGET_READ", "GENERATE", "WRITE", "VERIFY"):
        raise ValueError("Invalid retry stage")
    if type(attempts) is not int or attempts < 1:
        raise ValueError("Expected actual failed attempt count")
    if failure not in ("TRANSIENT", "AMBIGUOUS", "CONFLICT", "RATE_LIMIT",
                       "ACCESS_DENIED", "CONFIRMATION_REQUIRED", "INVALID_INPUT", "UNKNOWN"):
        raise ValueError("Invalid observed failure")
    if any(type(x) is not bool for x in (authorized, within_budget, head_fresh)):
        raise ValueError("Expected explicit boolean observations")
    if effect not in ("UNKNOWN", "PRESENT", "ABSENT"):
        raise ValueError("Invalid write effect")
    if stage != "WRITE" and (effect != "UNKNOWN" or head_fresh):
        raise ValueError("Write evidence is only valid for a write")
    if retry_after_seconds is not None and (
            failure != "RATE_LIMIT" or type(retry_after_seconds) is not int
            or retry_after_seconds < 0):
        raise ValueError("Invalid observed Retry-After")
    if remaining_seconds is not None and (type(remaining_seconds) is not int
            or not 0 <= remaining_seconds <= 86400):
        raise ValueError("Invalid observed remaining budget")
    unresolved = stage == "WRITE" and effect != "ABSENT"

    def result(action, next_attempt=None, delay=None):
        return {"action": action, "attempts": attempts, "nextAttempt": next_attempt,
                "delaySeconds": delay, "reconcileRequired": unresolved}

    if not authorized or failure == "ACCESS_DENIED":
        return result("BLOCKED")
    if not within_budget or remaining_seconds == 0:
        return result("TIME_END")
    if failure == "CONFIRMATION_REQUIRED":
        return result("AWAIT_CONFIRMATION")
    # A provider embargo applies to verification and reconciliation reads too.
    # After the final failed attempt, only unresolved write effects may need
    # later reconciliation; never schedule a fourth execution attempt.
    if failure == "RATE_LIMIT":
        if attempts >= MAX_OPERATION_ATTEMPTS and not unresolved:
            return result("CHANGE_STRATEGY")
        if retry_after_seconds is None:
            return result("OBSERVE_RETRY_AFTER")
        if retry_after_seconds > 0:
            # Never recommend a wait that consumes the entire remaining command
            # budget. Preserve the embargo and any unresolved write for resume.
            if remaining_seconds is not None and retry_after_seconds >= remaining_seconds:
                return result("PRESERVE_AND_RESUME", delay=retry_after_seconds)
            return result("WAIT_RETRY_AFTER", delay=retry_after_seconds)
    if stage == "WRITE" and effect == "PRESENT":
        return result("VERIFY_EXISTING")
    if stage == "WRITE" and effect == "UNKNOWN":
        return result("RECONCILE_WRITE")
    if failure == "INVALID_INPUT":
        return result("REVIEW_INPUT")
    if attempts >= MAX_OPERATION_ATTEMPTS:
        return result("CHANGE_STRATEGY")
    if stage == "WRITE":
        if failure == "CONFLICT" or not head_fresh:
            return result("REPLAN_WRITE")
    if failure in ("UNKNOWN", "CONFLICT"):
        return result("INSPECT")
    return result("RETRY", next_attempt=attempts + 1)



def scheduled_run_decision(plan, *, target_read, stage, write_authorized,
                           read_only, verified_units=0, remaining_tasks=True,
                           within_budget=True, dependent_blocked=False,
                           blocker_evidence=None, independent_tasks_available=False,
                           stop_reason=None, stop_evidence=None,
                           budget_evidence=None, scope_evidence=None,
                           reconciliation_access=None):
    """Combine startup evidence and continuation before allowing a final report.

    Pure classifier; the executor must observe facts and follow nextAction.
    reportAllowed is a policy decision, not a way to control the host.
    NO_VERIFIED_WORK is an observation, never by itself a stop reason.
    Budget exhaustion and scope exhaustion require independently observed
    evidence. On interruption, preserve the unresolved write stage and the
    first unfinished action; these fields do not authorize a future operation.
    """
    for flag in (target_read, write_authorized, read_only, remaining_tasks,
                 dependent_blocked, independent_tasks_available):
        if type(flag) is not bool:
            raise ValueError("Expected explicit boolean observations")
    if within_budget is not None and type(within_budget) is not bool:
        raise ValueError("Invalid budget observation")
    if reconciliation_access is not None and (type(reconciliation_access) is not bool
            or stage != "write_attempted"):
        raise ValueError("Reconciliation access applies only to a pending write")
    if reconciliation_access is False and (not dependent_blocked or blocker_evidence is None):
        raise ValueError("Denied reconciliation access requires observed blocker evidence")
    for evidence in (blocker_evidence, stop_evidence, budget_evidence, scope_evidence):
        if evidence is not None and (not isinstance(evidence, str) or not evidence.strip()):
            raise ValueError("Expected nonempty observed evidence")
    if not dependent_blocked and (blocker_evidence is not None or independent_tasks_available):
        raise ValueError("Blocker evidence requires a dependent blocker")
    if stop_reason not in (None, "USER_STOP", "HOST_LIMIT"):
        raise ValueError("Invalid stop reason")
    if (stop_reason is None) != (stop_evidence is None):
        raise ValueError("Stop reason and observed evidence must be paired")
    if budget_evidence is not None and within_budget is not False:
        raise ValueError("Budget exhaustion evidence requires exhausted budget")
    if not target_read and stage != "metadata":
        raise ValueError("Advanced stage requires target read")
    observed = startup_completion(plan, target_read=target_read,
                                  verified_units=verified_units)
    step = execution_gate(stage=stage, write_authorized=write_authorized,
                          read_only=read_only, verified_units=verified_units,
                          remaining_tasks=remaining_tasks)
    executable = plan["nextAction"] in ("READ_TARGET", "EXECUTE_NEXT_TASK")
    if scope_evidence is not None and (
            remaining_tasks or dependent_blocked or not target_read or not executable
            or stage not in ("standard", "verified")):
        raise ValueError("Scope exhaustion conflicts with unfinished or blocked work")

    pending = stage == "write_attempted"
    if pending:
        resume = "RECONCILE_WRITE"
    elif plan["nextAction"] in ("CHECK_TARGET_ACCESS", "READ_FALLBACK_SOURCE",
                                "STOP_DEPENDENT_WORK"):
        resume = plan["nextAction"]
    elif not target_read:
        resume = "READ_TARGET"
    elif scope_evidence is not None:
        resume = None
    elif step["nextAction"] == "REPORT_BLOCKED":
        resume = "REVIEW_AUTHORIZATION"
    elif step["nextAction"] == "REPORT_COMPLETE" or (
            not remaining_tasks and stage in ("metadata", "standard")):
        resume = "REVIEW_SCOPE"
    else:
        resume = step["nextAction"]

    def decision(action, status="CONTINUE", terminal=False):
        return {"nextAction": action, "status": status, "reportAllowed": terminal,
                "observedOutcome": observed, "verifiedUnits": verified_units,
                "pendingWrite": pending, "resumeAction": resume}

    if stop_reason is not None:
        return decision("REPORT_" + stop_reason, stop_reason, True)
    if within_budget is False:
        if budget_evidence is None:
            return decision("OBSERVE_CLOCK")
        return decision("REPORT_TIME_END", "TIME_END", True)
    if within_budget is None:
        return decision("OBSERVE_CLOCK")
    # A possible mutation must not be hidden by choosing independent work.
    # Keep one canonical ACTIVE operation until the result is reconciled.
    if pending and executable:
        if reconciliation_access is False:
            return decision("REPORT_BLOCKED", "BLOCKED", True)
        if dependent_blocked and reconciliation_access is not True:
            return decision("REVIEW_BLOCKER")
        return decision("RECONCILE_WRITE")
    if dependent_blocked:
        if blocker_evidence is None:
            return decision("REVIEW_BLOCKER")
        if independent_tasks_available and executable:
            return decision("SELECT_INDEPENDENT_TASK")
        return decision("REPORT_BLOCKED", "BLOCKED", True)
    if plan["nextAction"] == "STOP_DEPENDENT_WORK":
        return decision("REPORT_BLOCKED", "BLOCKED", True)
    if plan["nextAction"] in ("CHECK_TARGET_ACCESS", "READ_FALLBACK_SOURCE"):
        return decision(plan["nextAction"])
    if not target_read:
        return decision("READ_TARGET")
    if scope_evidence is not None:
        return decision("REPORT_COMPLETE", "WORK_VERIFIED" if verified_units
                        else "SCOPE_EXHAUSTED", True)
    if resume == "REVIEW_SCOPE":
        return decision("REVIEW_SCOPE")
    return decision(step["nextAction"], step["status"],
                    step["nextAction"] == "REPORT_BLOCKED")


def committed_repair_decision(*, repository, branch, commit_sha, observed_commit,
                              content_match, diff_in_scope, tests_required,
                              ci_head=None, ci_status=None):
    """Classify a committed repair before incrementing the verified-unit counter.

    The caller independently observes the commit, actual diff, file content
    and complete required CI. No IO or authority is supplied by this helper.
    """
    from autopilot.bootstrap import immutable_read_key, validate_branch_name
    from autopilot.operation_guard import verify_write

    validate_branch_name(branch)
    immutable_read_key(repository, commit_sha, "AGENTS.md")
    evidence = verify_write(commit_sha=commit_sha, observed_commit=observed_commit,
                            content_match=content_match, diff_in_scope=diff_in_scope,
                            tests_required=tests_required, ci_head=ci_head,
                            ci_status=ci_status)
    reasons = evidence["reasons"]
    if "COMMIT_UNCONFIRMED" in reasons:
        action, state = "RECONCILE_WRITE", "ACTIVE"
    elif "CONTENT_MISMATCH" in reasons or "DIFF_OUTSIDE_SCOPE" in reasons:
        action, state = "REVIEW_COMMITTED_DIFF", "VERIFY"
    elif "CI_NOT_VERIFIED" in reasons:
        if ci_head is not None and ci_head != commit_sha:
            action = "OBSERVE_EXACT_CI"
        elif ci_status == "failure":
            action = "DIAGNOSE_CI"
        elif ci_status in ("cancelled", "skipped", "timed_out", "neutral",
                           "action_required"):
            action = "REVIEW_CI_BLOCKER"
        else:
            action = "OBSERVE_EXACT_CI" if ci_status is None or ci_head is None else "WAIT_VERIFY"
        state = "VERIFY"
    else:
        action, state = "RECORD_VERIFIED_UNIT", "DONE"
    return {"repository": repository.lower(), "branch": branch,
            "commitSha": commit_sha, "state": state, "nextAction": action,
            "verified": evidence["verified"],
            "eligibleForVerifiedCount": evidence["verified"], "reasons": reasons}


def committed_repair_with_ci(*, repository, branch, commit_sha, observed_commit,
                             content_match, diff_in_scope, requirements,
                             observations):
    """Strict CI-required repair decision; never use an isolated green job as DONE.

    Requirements and observations must come from the authorized project's
    independently verified rules and current applicable workflow attempts.
    This adapter is pure and does not authenticate remote observations.
    """
    from autopilot.ci_diagnostics import diagnose_required_workflows

    diagnosis = diagnose_required_workflows(commit_sha,
        requirements=requirements, observations=observations)
    # Preserve the readback and diff precedence from the legacy adapter.
    result = committed_repair_decision(repository=repository, branch=branch,
        commit_sha=commit_sha, observed_commit=observed_commit,
        content_match=content_match, diff_in_scope=diff_in_scope,
        tests_required=True, ci_head=commit_sha,
        ci_status="success" if diagnosis["allRequiredPassed"] else None)
    if result["nextAction"] == "OBSERVE_EXACT_CI":
        states = {row["state"] for row in diagnosis["workflows"]}
        if states & {"MISSING", "STALE", "INCOMPLETE"}:
            action = "OBSERVE_EXACT_CI"
        elif states & {"CODE_FAILURE", "INFRA_FAILURE", "UNKNOWN_FAILURE"}:
            action = "DIAGNOSE_CI"
        elif "INTERRUPTED" in states:
            action = "REVIEW_CI_BLOCKER"
        else:
            action = "WAIT_VERIFY"
        result["nextAction"] = action
    return {**result, "ciEvidence": diagnosis}


def direct_recovery_plan(*, stage, attempts, failure, github_available,
                         repo_access, direct_authorized, direct_scope_complete,
                         within_budget, effect="UNKNOWN", head_fresh=False,
                         retry_after_seconds=None):
    """Recover a failed integration without duplicating an uncertain mutation.

    Reuse the canonical retry policy. A direct GitHub action is independently
    authorized and scoped; it does not prove native AutoPilot execution.
    The same attempt count, operation identity and original deadline must be
    retained by the caller. This classifier performs no calls or writes.
    """
    for flag in (github_available, direct_authorized, direct_scope_complete):
        if type(flag) is not bool:
            raise ValueError("Explicit integration observations required")
    if repo_access is not None and type(repo_access) is not bool:
        raise ValueError("Invalid repository access observation")
    decision = operation_retry(stage=stage, attempts=attempts, failure=failure,
        authorized=direct_authorized, within_budget=within_budget, effect=effect,
        head_fresh=head_fresh, retry_after_seconds=retry_after_seconds)
    def result(action, mode="BLOCKED"):
        return {**decision, "action": action, "mode": mode,
                "nextAttempt": decision["nextAttempt"] if action == "DIRECT_GITHUB_RETRY" else None,
                "sameOperationRequired": True}
    if not direct_authorized or not direct_scope_complete:
        return result("REVIEW_AUTHORIZATION")
    if decision["action"] in {"BLOCKED","TIME_END","AWAIT_CONFIRMATION","WAIT_RETRY_AFTER",
                              "OBSERVE_RETRY_AFTER","REVIEW_INPUT","CHANGE_STRATEGY"}:
        return result(decision["action"])
    if not github_available:
        return result("DEPENDENT_GITHUB_UNAVAILABLE")
    if repo_access is None:
        return result("CHECK_TARGET_ACCESS")
    if repo_access is False:
        return result("REVIEW_AUTHORIZATION")
    # Generation failures require an independent content-producing executor,
    # including inspection of unknown outcomes, not repository transport.
    if stage == "GENERATE":
        return result("REVIEW_EXECUTOR")
    if decision["action"] in {"RECONCILE_WRITE","VERIFY_EXISTING","REPLAN_WRITE","INSPECT"}:
        return result(decision["action"],"DIRECT_GITHUB")
    if decision["action"] == "RETRY":
        return result("DIRECT_GITHUB_RETRY","DIRECT_GITHUB")
    raise ValueError("Unrecognized recovery decision")
