"""Repeated local profile units with explicit independent verification.

The worktree and private checkpoint are the authority. No automatic remote
verification, publication, background service or host control is provided.
"""
from copy import deepcopy
from contextlib import nullcontext
from pathlib import Path
from autopilot.checkpoint import (advance_revision, load_checkpoint_file,
                                  save_checkpoint_file, validate_task_history,
                                  validate_profile_history)
from autopilot.concurrency import exclusive_file_lock
from autopilot.profile_runner import run_profile_unit, _private_scope
from autopilot.profile_pass import DEFAULT_BATCH_STEPS
from autopilot.runner import git, changes, stamp, _check_state_location
from autopilot.time_budget import (_instant, observe_budget, observe_retry_after,
                                   validate_retry_history, DEFAULT_COMMIT_SECONDS)
from autopilot.operation_profiler import OperationProfiler
from autopilot.live_clock import observed_reporter

_TRANSITIONS = {"NEXT_PASS", "RECHECK_PASS"}
_TERMINAL = {"COMPLETE", "TIME_END", "TIME_DRAIN", "PASS_LIMIT"}


def accept_verified_effect(worktree, repository, path, receipt, *, authorized, observed_at,
                           expected_state_identity=None):
    """Persist distinct criterion evidence for the exact pending local effect.

    Receipt is supplied by a trusted, independently authorized verifier.
    This validates binding and completeness; it cannot authenticate that verifier.
    """
    if type(authorized) is not bool:
        raise ValueError("Explicit verification authorization required")
    if not authorized:
        raise PermissionError("Acceptance is not authorized")
    worktree, path = Path(worktree).resolve(), Path(path).absolute()
    git_dir = Path(git(worktree, "rev-parse", "--absolute-git-dir")).resolve()
    with exclusive_file_lock(git_dir / "autopilot-run"):
        identity = _check_state_location(worktree, path.parent,
                                         expected_identity=expected_state_identity)
        cp, ref = _private_scope(worktree, path, repository, expected_identity=identity)
        head = git(worktree, "rev-parse", "HEAD")
        if changes(worktree) or head != cp["head"]:
            raise ValueError("Worktree effect requires reconciliation")
        if (not isinstance(receipt, dict) or set(receipt) !=
                {"repository","branch","head","revision","sessionId","deadlineAt","taskId","operationKey","commitSha","criteria"}):
            raise ValueError("Invalid independent verification receipt")
        revision = cp.get("checkpointRevision",0)
        if (receipt["repository"] != repository or receipt["branch"] != cp["branch"]
                or receipt["head"] != head or receipt["sessionId"] != cp.get("sessionId")
                or receipt["deadlineAt"] != cp["timeBudget"]["deadlineAt"]
                or type(receipt["revision"]) is not int
                or receipt["revision"] != revision):
            raise ValueError("Stale or foreign verification receipt")
        row = next((t for t in cp["tasks"] if t["id"] == receipt["taskId"]),None)
        if (row is None or row["state"] != "VERIFY" or not row.get("operationKey")
                or receipt["operationKey"] != row["operationKey"]
                or receipt["commitSha"] != row.get("commitSha")):
            raise ValueError("Receipt does not bind the pending operation")
        if row.get("commitSha") is not None and row["commitSha"] != head:
            raise ValueError("Pending commit is not the observed HEAD")
        evidence = receipt["criteria"]
        if (not isinstance(evidence,list) or len(evidence) != len(row["acceptance"])
                or any(not isinstance(e,dict) or set(e)!={"criterion","evidence"}
                       or not isinstance(e["evidence"],str) or not e["evidence"].strip()
                       or len(e["evidence"])>4096
                       or any(ord(c)<32 or ord(c)==127 for c in e["evidence"])
                       for e in evidence)
                or [e["criterion"] for e in evidence] != row["acceptance"]):
            raise ValueError("One independent evidence item required for every criterion")
        values = [e["evidence"] for e in evidence]
        if len(set(values)) != len(values) or set(values) & set(row["evidence"]):
            raise ValueError("Independent criterion evidence must be distinct and new")
        if any(v.startswith(("LOCAL_COMMIT:","LOCAL_NO_CHANGE:")) for v in values):
            raise ValueError("Local-effect marker is not criterion acceptance")
        clock = observe_budget(cp["timeBudget"],observed_at)
        if clock["state"] in {"OBSERVE_CLOCK","CLOCK_REGRESSED"}:
            raise ValueError("Fresh verification clock required")
        updated = advance_revision(cp,revision)
        target = next(t for t in updated["tasks"] if t["id"] == row["id"])
        target["evidence"].extend(values)
        target["state"]="DONE"
        updated["timeBudget"]=clock["budget"]
        _check_state_location(worktree,path.parent,expected_identity=identity)
        save_checkpoint_file(updated,path,expected_revision=revision)
        return {"taskId":row["id"],"revision":updated["checkpointRevision"],
                "head":head,"state":"DONE"}


def run_profile_loop(worktree, repository, path, *, roadmap, repair_ids,
                     execute=False, verify_effect=None, verification_authorized=False,
                     max_steps=DEFAULT_BATCH_STEPS, versions=None, works=None, tasks=None, commits=None,
                     later_commits=None, commit_seconds=DEFAULT_COMMIT_SECONDS, clock=stamp, report=None,
                     profiler=None, expected_state_identity=None, stop_before_pass=None):
    """Continue safe units and pass transitions until an observed boundary.

    verify_effect receives a private copy of the exact checkpoint and selected
    task ID. It must return independently observed criterion evidence or None.
    No verifier means stop at VERIFY, not replay or falsely complete. The
    bounded caller callback is not a host timer and must honor its own deadline.
    """
    if any(type(x) is not bool for x in (execute,verification_authorized)):
        raise ValueError("Explicit local execution and verification authorization required")
    if (verify_effect is not None and (not callable(verify_effect) or not verification_authorized)
            or type(max_steps) is not int or not 1<=max_steps<=10000
            or later_commits is not None and (type(later_commits) is not int or not 1<=later_commits<=10000)
            or not callable(clock) or (profiler is not None and not isinstance(profiler,OperationProfiler))):
        raise ValueError("Invalid continuation policy")
    report = observed_reporter(report)
    def measure(operation):
        return profiler.measure('local',operation) if profiler is not None else nullcontext()
    def measured_report(status,detail,when):
        emitted=report(status,detail,when)
        if profiler is not None and emitted is True:
            profiler.local_emission()
    reporter=measured_report if report is not None else None
    worktree, path = Path(worktree).resolve(), Path(path).absolute()
    identity = _check_state_location(worktree,path.parent,
                                     expected_identity=expected_state_identity)
    if identity is None:
        raise ValueError("Expected existing private checkpoint directory")
    verified=[]
    last=None
    admission_retries=0
    for step in range(1,max_steps+1):
        _check_state_location(worktree,path.parent,expected_identity=identity)
        before=load_checkpoint_file(path)
        number=before.get("profilePass",{}).get("passNumber",1)
        limit=later_commits if number>=3 and later_commits is not None else commits
        # An existing pass retains all four durable bounds. The selector
        # inherits them when the arguments are omitted; explicit bounds still
        # have to match the saved scope. A later cap applies only to a new pass.
        window=before.get("profilePass",{}).get("passWindow")
        if window is not None:
            limit=commits if number<3 else later_commits if later_commits is not None else commits
        with measure("profile-unit"):
            last=run_profile_unit(worktree,repository,path,roadmap=roadmap,repair_ids=repair_ids,
                execute=execute,versions=versions,works=works,tasks=tasks,commits=limit,
                commit_seconds=commit_seconds,clock=clock,report=reporter,
                expected_state_identity=identity, stop_before_pass=stop_before_pass)
        _check_state_location(worktree,path.parent,expected_identity=identity)
        action=last["action"]
        def result(status, next_action):
            return {"status":status,"nextAction":next_action,"steps":step,
                    "verifiedTaskIds":list(verified),"lastDecision":last,
                    "localMeasurements":profiler.summary() if profiler is not None else None}
        if action in _TERMINAL:
            return result(action,None if action=="COMPLETE" else "RESUME_CHECKPOINT")
        if not execute:
            return result("PLAN_ONLY",action)
        if action=="RETRY_ADMISSION":
            # Safe only before the ACTIVE claim and executor invocation.
            # Bound consecutive pre-claim retries; never replay an effect.
            admission_retries+=1
            if admission_retries>=3:
                return result("PENDING","REVIEW_ADMISSION")
            continue
        admission_retries=0
        if action in _TRANSITIONS:
            current=load_checkpoint_file(path)
            if current.get("checkpointRevision",0)<=before.get("checkpointRevision",0):
                return result("RECONCILE_REQUIRED",action)
            continue
        if action != "VERIFY_REMOTE" or verify_effect is None:
            return result("PENDING",action)
        cp=load_checkpoint_file(path)
        row=next((t for t in cp["tasks"] if t["id"]==last["taskId"]),None)
        if row is None or row["state"]!="VERIFY":
            return result("PENDING","RECONCILE_VERIFY")
        now=clock()
        observed=observe_budget(cp["timeBudget"],now,reserve_seconds=10)
        if observed["state"]!="RUNNING":
            return result("PENDING","VERIFY_REMOTE")
        # A newer provider hold may have been recorded after unit selection.
        # Verification may itself contact the provider: do not invoke it early.
        if "retryAfter" in cp:
            gate=observe_retry_after(cp["retryAfter"],now)
            if gate is not None:
                if reporter is not None:
                    reporter("WAIT", "Independent verification deferred: " + gate, now)
                return result("PENDING",gate)
        with measure('independent-verification'):
            receipt=verify_effect(deepcopy(cp),row["id"])
        _check_state_location(worktree,path.parent,expected_identity=identity)
        if receipt is None:
            return result("PENDING","VERIFY_REMOTE")
        if load_checkpoint_file(path)!=cp:
            return result("RECONCILE_REQUIRED","VERIFY_REMOTE")
        with measure("checkpoint-acceptance"):
            accepted=accept_verified_effect(worktree,repository,path,receipt,
                          authorized=verification_authorized,observed_at=clock(),
                          expected_state_identity=identity)
        verified.append(accepted["taskId"])
        if reporter is not None:
            reporter("OK","Independent criterion receipt recorded; select next unit",clock())
    return {"status":"STEP_LIMIT","nextAction":"RESUME_CHECKPOINT",
            "steps":max_steps,"verifiedTaskIds":verified,"lastDecision":last,
            "localMeasurements":profiler.summary() if profiler is not None else None}


def run_profile_command(worktree, repository, path, *, clock=stamp, report=None,
                        max_batches=10000, development_passes=None, repeat_pass_cycles=False, **options):
    """Repeat the same authorized local command at bounded STEP_LIMIT boundaries.

    Reuse the original private checkpoint, deadline, options and callbacks.
    Never launch a new process or chat turn, replay PENDING, or reset attempts.
    A fresh clock and durable semantic progress are required for every reentry.
    """
    if (not callable(clock) or (report is not None and not callable(report))
            or type(max_batches) is not int or not 1 <= max_batches <= 10000
            or type(repeat_pass_cycles) is not bool
            or repeat_pass_cycles and development_passes is None
            or "expected_state_identity" in options or "stop_before_pass" in options
            or development_passes is not None and (type(development_passes) is not int
                                                   or not 1 <= development_passes <= 10000)):
        raise ValueError("Invalid command continuation policy")
    profiler = options.get("profiler")
    if profiler is not None and not isinstance(profiler, OperationProfiler):
        raise ValueError("Invalid command profiler")
    report = observed_reporter(report)
    def command_report(status, detail, when):
        if report(status, detail, when) is True and profiler is not None:
            profiler.local_emission()
    first = clock()
    worktree, path = Path(worktree).resolve(), Path(path).absolute()
    identity = _check_state_location(worktree,path.parent)
    if identity is None:
        raise ValueError("Expected existing private checkpoint directory")
    initial, _ = _private_scope(worktree,path,repository,expected_identity=identity)
    def binding(cp):
        return (cp["repository"],cp["branch"],cp.get("sessionId"),
                cp["timeBudget"]["startedAt"],cp["timeBudget"]["deadlineAt"])
    original = binding(initial)
    # Copy only declarative inputs; callbacks retain their explicit authority.
    config = dict(options)
    for key in ("roadmap","repair_ids"):
        if key in config:
            config[key] = deepcopy(config[key])
    # Count durable development windows, not technical STEP_LIMIT batches.
    # Repair pass 1 is separate. This absolute boundary is fixed for this
    # invocation and its reentries; a new explicit command may request more.
    first_development = max(2, initial.get("profilePass", {}).get("passNumber", 1))
    stop_before = None if development_passes is None else first_development + development_passes
    if stop_before is not None:
        if stop_before > 1000001:
            raise ValueError("Development pass boundary exceeds checkpoint range")
        config["stop_before_pass"] = stop_before
    last_clock = _instant(initial["timeBudget"]["lastObservedAt"])
    initial_clock = _instant(first) if first is not None else None
    checkpoint_gap = (int((initial_clock-last_clock).total_seconds())
                      if initial_clock is not None and initial_clock >= last_clock else None)
    verified = []
    steps = batches = completed_cycles = 0
    last = None

    def result(status, next_action):
        output = {**(last or {}),"status":status,"nextAction":next_action,
                "steps":steps,"batches":batches,"verifiedTaskIds":list(verified),
                "developmentPassLimit":development_passes,"stopBeforePass":stop_before,
                "repeatPassCycles":repeat_pass_cycles,"completedPassCycles":completed_cycles,
                "checkpointObservationGapSeconds":checkpoint_gap}
        if profiler is not None:
            output["localMeasurements"] = profiler.summary()
        return output

    def initial_gap_detail(detail):
        if batches==0 and checkpoint_gap is not None and checkpoint_gap>=30:
            return (detail+"; checkpointObservationGap="+str(checkpoint_gap)
                    +"s; cause=UNKNOWN; no restart or stall proof")
        return detail

    def checked_clock():
        nonlocal last_clock
        now = clock()
        if now is not None:
            current = _instant(now)
            if current < last_clock:
                raise ValueError("Command clock regressed; reconcile checkpoint")
            last_clock = current
        return now

    def progress(cp):
        return ({t["id"] for t in cp["tasks"] if t["state"]=="DONE"},
                cp.get("profilePass"))

    while batches < max_batches:
        before, _ = _private_scope(worktree,path,repository,expected_identity=identity)
        if binding(before)!=original:
            return result("RECONCILE_REQUIRED","REVIEW_COMMAND_IDENTITY")
        now = first if batches==0 else clock()
        observed = observe_budget(before["timeBudget"],now,reserve_seconds=10)
        state = observed["state"]
        if now is not None and _instant(now)<last_clock:
            state = "CLOCK_REGRESSED"
        if state!="RUNNING":
            # Persist a genuine drain/end observation before returning. A restart
            # must not admit work using a clock older than the observed expiry.
            if state in ("TIME_END","DRAIN") and observed["budget"]!=before["timeBudget"]:
                git_dir=Path(git(worktree,"rev-parse","--absolute-git-dir")).resolve()
                with exclusive_file_lock(git_dir/"autopilot-run"):
                    current,_=_private_scope(worktree,path,repository,expected_identity=identity)
                    if current!=before:
                        return result("RECONCILE_REQUIRED","REVIEW_COMMAND_IDENTITY")
                    revision=before.get("checkpointRevision",0)
                    updated=advance_revision(before,revision)
                    updated["timeBudget"]=observed["budget"]
                    _check_state_location(worktree,path.parent,expected_identity=identity)
                    save_checkpoint_file(updated,path,expected_revision=revision)
            if report is not None:
                command_report("BLOCKED",initial_gap_detail("Command time gate: "+state),
                       None if state in ("OBSERVE_CLOCK","CLOCK_REGRESSED") else now)
            return result(state if state!="DRAIN" else "TIME_DRAIN","RESUME_CHECKPOINT")
        last_clock = _instant(now)
        if "retryAfter" in before:
            hold = observe_retry_after(before["retryAfter"],now)
            if hold is not None:
                if report is not None:
                    command_report("WAIT",initial_gap_detail("Command provider gate: "+hold),now)
                return result("PENDING",hold)
        if report is not None:
            command_report("PLAN",initial_gap_detail("Command batch "+str(batches+1)+
                   "; original deadline="+original[-1]),now)
        # Recheck the same private namespace and command binding after reporting.
        if _private_scope(worktree,path,repository,expected_identity=identity)[0]!=before:
            return result("RECONCILE_REQUIRED","REVIEW_COMMAND_IDENTITY")
        last = run_profile_loop(worktree,repository,path,clock=checked_clock,
                     report=report,expected_state_identity=identity,**config)
        batches += 1
        steps += last["steps"]
        after, _ = _private_scope(worktree,path,repository,expected_identity=identity)
        if binding(after)!=original:
            return result("RECONCILE_REQUIRED","REVIEW_COMMAND_IDENTITY")
        # A returned worker result is not authority for another batch.
        # Independently re-read durable history before accepting its receipt.
        before_ids = {row["id"] for row in before["tasks"]}
        after_ids = {row["id"] for row in after["tasks"]}
        done_ids = {row["id"] for row in after["tasks"] if row["state"] == "DONE"}
        prior_done = {row["id"] for row in before["tasks"] if row["state"] == "DONE"}
        claimed_verified = last["verifiedTaskIds"]
        old_pass = before.get("profilePass")
        new_pass = after.get("profilePass")
        try:
            validate_task_history(before["tasks"], after["tasks"])
            validate_retry_history(before.get("retryAfter"), after.get("retryAfter"))
            # A batch may traverse several valid transitions. Only compare
            # individual windows when the pass number has not advanced.
            if old_pass is not None:
                if new_pass is None or new_pass["passNumber"] < old_pass["passNumber"]:
                    raise ValueError("Batch pass regressed")
                if new_pass["passNumber"] == old_pass["passNumber"]:
                    validate_profile_history(before, after)
        except ValueError:
            return result("RECONCILE_REQUIRED","REVIEW_PROGRESS")
        if (before_ids != after_ids
                or after.get("checkpointRevision",0) < before.get("checkpointRevision",0)
                or _instant(after["timeBudget"]["lastObservedAt"]) < _instant(before["timeBudget"]["lastObservedAt"])
                or not isinstance(claimed_verified,list)
                or any(not isinstance(task,str) or task not in done_ids-prior_done
                       for task in claimed_verified)
                or len(set(claimed_verified)) != len(claimed_verified)
                or set(claimed_verified) != done_ids-prior_done
                or (last["status"] == "COMPLETE" and done_ids != after_ids)
                or (last["status"] == "PASS_LIMIT" and (stop_before is None
                    or new_pass is None or new_pass["passNumber"] < stop_before))):
            return result("RECONCILE_REQUIRED","REVIEW_PROGRESS")
        for task in claimed_verified:
            if task not in verified:
                verified.append(task)
        if last["status"]=="PASS_LIMIT":
            # The prior boundary must be reached exactly, with no sixth window
            # admitted. Do not treat a fabricated or overshot boundary as progress.
            if new_pass["passNumber"] != stop_before or new_pass["passWindow"] is not None:
                return result("RECONCILE_REQUIRED","REVIEW_PROGRESS")
            completed_cycles += 1
            if not repeat_pass_cycles:
                return result("PASS_LIMIT",last.get("nextAction"))
            if stop_before + development_passes > 1000001:
                return result("PASS_LIMIT","RESUME_CHECKPOINT")
            stop_before += development_passes
            config["stop_before_pass"] = stop_before
            # Next iteration rechecks the actual clock, original deadline,
            # provider hold and checkpoint before starting another cycle.
            continue
        if last["status"]!="STEP_LIMIT":
            return result(last["status"],last.get("nextAction"))
        # A revision alone may be a repeated clock write, not useful progress.
        if (after.get("checkpointRevision",0)<=before.get("checkpointRevision",0)
                or progress(after)==progress(before)):
            return result("RECONCILE_REQUIRED","REVIEW_PROGRESS")
    return result("BATCH_LIMIT","RESUME_CHECKPOINT")
