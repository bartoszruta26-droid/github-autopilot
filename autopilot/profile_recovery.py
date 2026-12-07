"""Explicit local recovery of a previously committed profile unit.

The operator independently establishes provenance and authorizes reconciliation.
A matching Git message is correlation, not authentication. No executor, new
commit, push, automatic acceptance or reset of an uncertain effect occurs here.
"""
import json
from pathlib import Path
import re
import sys

from autopilot.checkpoint import advance_revision, load_checkpoint_file, save_checkpoint_file, _identity
from autopilot.concurrency import exclusive_file_lock
from autopilot.profile_runner import (_private_scope, _profile_commit_message,
    emit_profile_status, _ProfileArgumentParser)
from autopilot.live_clock import observed_reporter
from autopilot.runner import git, changes, stamp, verify_repo, _check_state_location, _nul_paths, _protected
from autopilot.time_budget import observe_budget


def recover_profile_commit(worktree, repository, checkpoint, *, expected_commit,
                           expected_operation_key, observed_at, authorized):
    """Recover a specifically confirmed existing commit into VERIFY, not DONE."""
    verify_repo(repository)
    if type(authorized) is not bool:
        raise ValueError("Explicit reconciliation authorization required")
    if not authorized:
        raise PermissionError("Local commit reconciliation not authorized")
    if (not isinstance(expected_commit, str) or not re.fullmatch(r"[a-f0-9]{40}", expected_commit)
            or not _identity(expected_operation_key)):
        raise ValueError("Exact commit and operation identity required")
    worktree, path = Path(worktree).resolve(), Path(checkpoint).absolute()
    git_dir = Path(git(worktree, "rev-parse", "--absolute-git-dir")).resolve()
    with exclusive_file_lock(git_dir / "autopilot-run"):
        cp, ref = _private_scope(worktree, path, repository)
        head = git(worktree, "rev-parse", "HEAD")
        if head != expected_commit:
            raise ValueError("Expected commit is not the observed HEAD")
        if changes(worktree):
            raise RuntimeError("Dirty worktree requires manual reconciliation")
        row = next((t for t in cp["tasks"] if t.get("operationKey")==expected_operation_key), None)
        if row is None:
            raise ValueError("Operation does not match retained claim")
        clock = observe_budget(cp["timeBudget"], observed_at)
        if clock["state"] in {"OBSERVE_CLOCK", "CLOCK_REGRESSED"}:
            raise ValueError("Fresh recovery clock required")
        marker = "LOCAL_COMMIT:" + head
        if (row["state"] in {"VERIFY","DONE"} and cp["head"]==head
                and row.get("commitSha")==head and marker in row["evidence"]):
            return {"action":"ALREADY_RECORDED","commitSha":head,"taskId":row["id"],
                    "checkpointRevision":cp.get("checkpointRevision",0)}
        if (row["state"]!="ACTIVE" or "commitSha" in row or not cp.get("profilePass")
                or row.get("attempts",0)<1 or row.get("externalDependsOn")):
            raise ValueError("Recoverable ACTIVE profile claim required")
        revision = cp.get("checkpointRevision",0)
        if git(worktree,"rev-list","--parents","-n","1",head).split()!=[head,cp["head"]]:
            raise ValueError("Commit must be the single direct child of retained HEAD")
        subject,binding = _profile_commit_message(row,revision)
        if git(worktree,"show","-s","--format=%B",head)!=subject+"\n\n"+binding:
            raise ValueError("Commit message does not bind retained operation and claim revision")
        files = _nul_paths(worktree,"diff","--name-only","--no-renames","-z",cp["head"],head)
        if not files or any(_protected(f) for f in files):
            raise ValueError("Recovered commit has empty or protected changes")
        if (load_checkpoint_file(path)!=cp or git(worktree,"rev-parse","HEAD")!=head
                or git(worktree,"rev-parse","--symbolic-full-name","HEAD")!=ref or changes(worktree)):
            raise RuntimeError("Recovery observation changed")
        _check_state_location(worktree,path.parent)
        updated=advance_revision(cp,revision)
        target=next(t for t in updated["tasks"] if t["id"]==row["id"])
        target["state"]="VERIFY"
        target["commitSha"]=head
        target["evidence"].append(marker)
        updated["head"]=head
        updated["timeBudget"]=clock["budget"]
        counts=updated["profilePass"]["commitCounts"]
        counts[target["id"]]=counts.get(target["id"],0)+1
        save_checkpoint_file(updated,path,expected_revision=revision)
        return {"action":"VERIFY_REMOTE","commitSha":head,"taskId":row["id"],
                "checkpointRevision":updated["checkpointRevision"]}


def main(argv=None):
    parser=_ProfileArgumentParser(description=__doc__, clock=stamp, report=emit_profile_status)
    parser.add_argument("--repo",required=True)
    parser.add_argument("--worktree",type=Path,required=True)
    parser.add_argument("--checkpoint",type=Path,required=True)
    parser.add_argument("--expected-commit",required=True)
    parser.add_argument("--operation-key",required=True)
    parser.add_argument("--execute",action="store_true",help="Confirm independent provenance review and authorize recovery")
    args=parser.parse_args(argv)
    report=observed_reporter(emit_profile_status)
    try:
        report("PLAN","Initialize local profile reconciliation",stamp())
        result=recover_profile_commit(args.worktree,args.repo,args.checkpoint,
            expected_commit=args.expected_commit,expected_operation_key=args.operation_key,
            observed_at=stamp(),authorized=args.execute)
    except (OSError,ValueError,RuntimeError) as exc:
        report("ERR","Recovery not confirmed: "+type(exc).__name__+"; retain prior state",stamp())
        return 2
    report("OK","Observed reconciliation: "+result["action"]+"; no new task acceptance",stamp())
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    return 0


if __name__=="__main__":
    sys.exit(main())
