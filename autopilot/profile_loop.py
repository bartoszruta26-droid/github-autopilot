"""Repeated local profile units with explicit independent verification.

The worktree and private checkpoint are the authority. No automatic remote
verification, publication, background service or host control is provided.
"""
from copy import deepcopy
from contextlib import nullcontext
from pathlib import Path
from autopilot.checkpoint import (advance_revision, load_checkpoint_file,
                                  save_checkpoint_file)
from autopilot.concurrency import exclusive_file_lock
from autopilot.profile_runner import run_profile_unit, _private_scope
from autopilot.runner import git, changes, stamp, _check_state_location
from autopilot.time_budget import observe_budget, observe_retry_after
from autopilot.operation_profiler import OperationProfiler

_TRANSITIONS = {"NEXT_PASS", "RECHECK_PASS"}
_TERMINAL = {"COMPLETE", "TIME_END", "TIME_DRAIN"}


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
                     max_steps=576, versions=4, works=12, tasks=12, commits=8,
                     later_commits=None, commit_seconds=180, clock=stamp, report=None,
                     profiler=None):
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
    def measure(operation):
        return profiler.measure('local',operation) if profiler is not None else nullcontext()
    def measured_report(status,detail,when):
        emitted=report(status,detail,when)
        if profiler is not None and emitted is True:
            profiler.local_emission()
    reporter=measured_report if report is not None else None
    worktree, path = Path(worktree).resolve(), Path(path).absolute()
    identity = _check_state_location(worktree,path.parent)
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
        with measure("profile-unit"):
            last=run_profile_unit(worktree,repository,path,roadmap=roadmap,repair_ids=repair_ids,
                execute=execute,versions=versions,works=works,tasks=tasks,commits=limit,
                commit_seconds=commit_seconds,clock=clock,report=reporter,
                expected_state_identity=identity)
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
