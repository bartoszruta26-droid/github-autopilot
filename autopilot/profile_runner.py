"""Local repair-first execution of one admitted unit.

The caller supplies an authorized worktree and a private checkpoint. No push,
automatic remote executor, or automatic task acceptance is implemented here.
An interrupted effect stays ACTIVE for reconciliation; a local commit stays
VERIFY until an independent verifier establishes all acceptance criteria.
"""
from pathlib import Path
import hashlib
import json
import os
import re
import stat
import time
from autopilot.checkpoint import load_checkpoint_file, save_checkpoint_file, advance_revision
from autopilot.concurrency import exclusive_file_lock
from autopilot.profile_step import select_profile_step
from autopilot.runner import (git, changes, invoke, stamp, verify_repo,
    _check_state_location, _protected, _stage_reviewed_paths, _EXECUTOR_TIMEOUT)
from autopilot.time_budget import commit_admission, DEFAULT_COMMIT_SECONDS


def _private_scope(worktree, path, repository):
    if path.name != "checkpoint.json" or path != path.resolve():
        raise ValueError("Expected private checkpoint.json without symlink traversal")
    info = path.parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Expected owner-only checkpoint directory")
    _check_state_location(worktree, path.parent)
    cp = load_checkpoint_file(path)
    ref = git(worktree, "rev-parse", "--symbolic-full-name", "HEAD")
    if (cp.get("repository") != repository or not ref.startswith("refs/heads/")
            or cp.get("branch") not in (ref, ref[len("refs/heads/"):])):
        raise ValueError("Checkpoint repository or branch mismatch")
    return cp, ref


def run_profile_unit(worktree, repository, checkpoint, *, roadmap, repair_ids,
                     execute=False, versions=4, works=12, tasks=12, commits=8,
                     commit_seconds=DEFAULT_COMMIT_SECONDS, clock=stamp):
    """Choose one unit and optionally perform an explicitly authorized local effect.

    The worktree lock is shared with the legacy runner. Every durable change
    uses revision CAS. Never retry an interrupted write automatically.
    """
    verify_repo(repository)
    if type(execute) is not bool or not callable(clock):
        raise ValueError("Explicit local execution preference and clock required")
    if type(commit_seconds) is not int or not 1 <= commit_seconds <= DEFAULT_COMMIT_SECONDS:
        raise ValueError("Invalid commit duration")
    worktree = Path(worktree).resolve()
    path = Path(checkpoint).absolute()
    git_dir = Path(git(worktree, "rev-parse", "--absolute-git-dir")).resolve()
    with exclusive_file_lock(git_dir / "autopilot-run"):
        cp, ref = _private_scope(worktree, path, repository)
        head = git(worktree, "rev-parse", "HEAD")
        if changes(worktree):
            raise RuntimeError("Dirty worktree requires reconciliation")
        decision = select_profile_step(path, roadmap=roadmap, repair_ids=repair_ids,
            observed_head=head, observed_at=clock(), versions=versions,
            works=works, tasks=tasks, commits=commits)
        if not execute or decision["action"] != "EXECUTE":
            return decision
        cp, current_ref = _private_scope(worktree, path, repository)
        revision = cp.get("checkpointRevision", 0)
        if (revision != decision["checkpointRevision"] or cp["head"] != head
                or current_ref != ref or git(worktree, "rev-parse", "HEAD") != head):
            raise RuntimeError("Profile selection changed before claim")
        admission = commit_admission(cp["timeBudget"], clock(),
            reserve_seconds=10, per_commit_seconds=commit_seconds)
        if not admission["admit"]:
            return {**decision, "action": "TIME_DRAIN" if admission["state"] == "RUNNING"
                    else admission["state"], "commitTimeoutSeconds": 0}
        deadline = time.monotonic() + min(admission["timeoutSeconds"], decision["commitTimeoutSeconds"])
        claimed = advance_revision(cp, revision)
        task = next(row for row in claimed["tasks"] if row["id"] == decision["taskId"])
        if task["state"] != "READY" or task.get("attempts", 0) >= 3:
            raise RuntimeError("Selected task is no longer claimable")
        identity = [repository, ref, cp.get("sessionId"), task["id"]]
        key = hashlib.sha256(json.dumps(identity, ensure_ascii=True,
                             separators=(",", ":")).encode("ascii")).hexdigest()
        task.setdefault("operationKey", "profile:" + key)
        task["state"] = "ACTIVE"
        task["attempts"] = task.get("attempts", 0) + 1
        claimed["timeBudget"] = admission["budget"]
        prompt = ("Repository: " + repository + "\nTask ID: " + task["id"]
                  + "\nAcceptance criteria:\n" + "\n".join(task["acceptance"])
                  + "\nMake one scoped change. Never modify .github, credentials, permissions, "
                    "billing or deployments. Never push or create a PR. "
                    "Return JSON with summary:string, changed:boolean and tests:string.")
        if len(prompt) > 16000:
            raise ValueError("Profile task prompt exceeds local bound")
        save_checkpoint_file(claimed, path, expected_revision=revision)
        remaining = int(deadline - time.monotonic())
        if remaining < 1:
            raise RuntimeError("Executor admission expired; reconcile ACTIVE task")
        token = _EXECUTOR_TIMEOUT.set(remaining)
        try:
            response = invoke(prompt, worktree)
        finally:
            _EXECUTOR_TIMEOUT.reset(token)
        if time.monotonic() >= deadline:
            raise RuntimeError("Unit deadline expired; reconcile ACTIVE task")
        if (git(worktree, "rev-parse", "HEAD") != head
                or git(worktree, "rev-parse", "--symbolic-full-name", "HEAD") != ref):
            raise RuntimeError("Executor changed HEAD or branch")
        _check_state_location(worktree, path.parent)
        # Re-read the claim before staging or creating a commit.
        if load_checkpoint_file(path) != claimed:
            raise RuntimeError("Claim changed during execution")
        files = changes(worktree)
        if bool(files) != response["changed"] or any(_protected(f) for f in files):
            raise RuntimeError("Unreviewed executor changes")
        sha = None
        if files:
            _stage_reviewed_paths(worktree, files)
            git(worktree, "diff", "--cached", "--check")
            if time.monotonic() >= deadline:
                raise RuntimeError("Commit admission expired; reconcile ACTIVE task")
            label = task["id"] if re.fullmatch(r"AP-[0-9]{3}(?:[.][a-z])?", task["id"]) else "scoped unit"
            git(worktree, "commit", "-m", "autopilot: " + label)
            sha = git(worktree, "rev-parse", "HEAD")
            if git(worktree, "rev-parse", "HEAD^") != head:
                raise RuntimeError("Unexpected local commit parent")
        if changes(worktree) or git(worktree, "rev-parse", "--symbolic-full-name", "HEAD") != ref:
            raise RuntimeError("Local effect requires reconciliation")
        _check_state_location(worktree, path.parent)
        updated = advance_revision(claimed, claimed["checkpointRevision"])
        row = next(item for item in updated["tasks"] if item["id"] == task["id"])
        row["state"] = "VERIFY"
        if sha is not None:
            row["commitSha"] = sha
            updated["head"] = sha
            counts = updated["profilePass"]["commitCounts"]
            counts[row["id"]] = counts.get(row["id"], 0) + 1
        # These are observed local effects, not acceptance evidence from the executor.
        row["evidence"].append("LOCAL_COMMIT:" + sha if sha else "LOCAL_NO_CHANGE:" + head)
        save_checkpoint_file(updated, path, expected_revision=claimed["checkpointRevision"])
        return {**decision, "action": "VERIFY_REMOTE", "commitSha": sha,
                "checkpointRevision": updated["checkpointRevision"],
                "localEffect": "COMMIT" if sha else "NO_CHANGE"}
