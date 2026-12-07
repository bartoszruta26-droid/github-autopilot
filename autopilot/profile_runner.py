"""Local repair-first execution of one admitted unit.

The caller supplies an authorized worktree and a private checkpoint. No push,
automatic remote executor, or automatic task acceptance is implemented here.
An interrupted effect stays ACTIVE for reconciliation; a local commit stays
VERIFY until an independent verifier establishes all acceptance criteria.
"""
import argparse
from pathlib import Path
import hashlib
import json
import os
import re
import stat
import sys
import time
from autopilot.checkpoint import (load_checkpoint_file, save_checkpoint_file, advance_revision,
    _unique_json_object, _reject_json_constant, _finite_json_float, _identity)
from autopilot.concurrency import exclusive_file_lock
from autopilot.profile_step import select_profile_step
from autopilot.runner import (git, changes, invoke, stamp, verify_repo,
    _check_state_location, _protected, _stage_reviewed_paths, _EXECUTOR_TIMEOUT,
    _EXECUTOR_REPORT, emit_executor_wait, executor_wait_detail)
from autopilot.time_budget import commit_admission, DEFAULT_COMMIT_SECONDS
from autopilot.verbose import two_line_message


def _private_scope(worktree, path, repository, *, expected_identity=None):
    if path.name != "checkpoint.json" or path != path.resolve():
        raise ValueError("Expected private checkpoint.json without symlink traversal")
    info = path.parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Expected owner-only checkpoint directory")
    _check_state_location(worktree, path.parent, expected_identity=expected_identity)
    cp = load_checkpoint_file(path)
    ref = git(worktree, "rev-parse", "--symbolic-full-name", "HEAD")
    if (cp.get("repository") != repository or not ref.startswith("refs/heads/")
            or cp.get("branch") not in (ref, ref[len("refs/heads/"):])):
        raise ValueError("Checkpoint repository or branch mismatch")
    return cp, ref


def _profile_commit_message(task, claim_revision):
    """Bind a runner-created local commit to its durable claim."""
    label = task["id"] if re.fullmatch(r"AP-[0-9]{3}(?:[.][a-z])?", task["id"]) else "scoped unit"
    key = task.get("operationKey")
    if (not _identity(key) or type(claim_revision) is not int or claim_revision < 1):
        raise ValueError("Invalid local profile claim identity")
    # Operation keys are opaque and may predate the profile runner. Retain the
    # private key unchanged in the checkpoint; put only a correlation digest
    # in Git history, never the raw value.
    digest=hashlib.sha256(json.dumps(key,ensure_ascii=True,
                         separators=(",",":")).encode("ascii")).hexdigest()
    return ("autopilot: " + label, "AutoPilot-Operation-SHA256: " + digest
            + "\nAutoPilot-Claim-Revision: " + str(claim_revision))


def run_profile_unit(worktree, repository, checkpoint, *, roadmap, repair_ids,
                     execute=False, versions=None, works=None, tasks=None, commits=None,
                     commit_seconds=DEFAULT_COMMIT_SECONDS, clock=stamp, report=None,
                     expected_state_identity=None, stop_before_pass=None):
    """Choose one unit and optionally perform an explicitly authorized local effect.

    The worktree lock is shared with the legacy runner. Every durable change
    uses revision CAS. Never retry an interrupted write automatically.
    """
    verify_repo(repository)
    if type(execute) is not bool or not callable(clock) or (report is not None and not callable(report)):
        raise ValueError("Explicit local execution preference and clock required")
    if type(commit_seconds) is not int or not 1 <= commit_seconds <= DEFAULT_COMMIT_SECONDS:
        raise ValueError("Invalid commit duration")
    def emit(status, detail):
        if report is not None:
            report(status, detail, clock())
    worktree = Path(worktree).resolve()
    path = Path(checkpoint).absolute()
    git_dir = Path(git(worktree, "rev-parse", "--absolute-git-dir")).resolve()
    with exclusive_file_lock(git_dir / "autopilot-run"):
        identity = _check_state_location(worktree, path.parent,
                                         expected_identity=expected_state_identity)
        if identity is None:
            raise ValueError("Expected existing private checkpoint directory")
        cp, ref = _private_scope(worktree, path, repository, expected_identity=identity)
        head = git(worktree, "rev-parse", "HEAD")
        if changes(worktree):
            raise RuntimeError("Dirty worktree requires reconciliation")
        emit("PLAN", "Select next authorized profile task from current HEAD and checkpoint")
        _check_state_location(worktree, path.parent, expected_identity=identity)
        decision = select_profile_step(path, roadmap=roadmap, repair_ids=repair_ids,
            observed_head=head, observed_at=clock(), versions=versions,
            works=works, tasks=tasks, commits=commits, stop_before_pass=stop_before_pass)
        if not execute or decision["action"] != "EXECUTE":
            status = "WAIT" if decision["action"] in {"VERIFY_REMOTE", "RECONCILE_ACTIVE", "RECONCILE_HEAD", "VERIFY_EXISTING"} else "OK"
            emit(status, "Observed selector decision: " + decision["action"] + "; no executor invoked")
            _check_state_location(worktree, path.parent, expected_identity=identity)
            return decision
        cp, current_ref = _private_scope(worktree, path, repository, expected_identity=identity)
        revision = cp.get("checkpointRevision", 0)
        if (revision != decision["checkpointRevision"] or cp["head"] != head
                or current_ref != ref or git(worktree, "rev-parse", "HEAD") != head):
            raise RuntimeError("Profile selection changed before claim")
        admission = commit_admission(cp["timeBudget"], clock(),
            reserve_seconds=10, per_commit_seconds=commit_seconds)
        def decline(action):
            # Persist the fresh wall-clock observation, not an ACTIVE claim.
            # No executor has been invoked and no operation attempt was spent.
            declined_revision = revision
            if admission["budget"] != cp["timeBudget"]:
                observed = advance_revision(cp, revision)
                observed["timeBudget"] = admission["budget"]
                save_checkpoint_file(observed, path, expected_revision=revision)
                declined_revision = observed["checkpointRevision"]
            return {**decision, "action": action,
                    "terminal": action in {"TIME_DRAIN", "TIME_END"},
                    "budget": admission["budget"],
                    "time": {key: admission[key] for key in
                             ("state", "budget", "elapsedSeconds", "remainingSeconds", "overrunSeconds")},
                    "checkpointRevision": declined_revision, "commitTimeoutSeconds": 0}
        if not admission["admit"]:
            return decline("TIME_DRAIN" if admission["state"] in {"RUNNING", "DRAIN"}
                           else admission["state"])
        deadline = time.monotonic() + min(admission["timeoutSeconds"], decision["commitTimeoutSeconds"])
        claimed = advance_revision(cp, revision)
        task = next(row for row in claimed["tasks"] if row["id"] == decision["taskId"])
        if task["state"] != "READY" or task.get("attempts", 0) >= 3:
            raise RuntimeError("Selected task is no longer claimable")
        operation_identity = [repository, ref, cp.get("sessionId"), task["id"]]
        key = hashlib.sha256(json.dumps(operation_identity, ensure_ascii=True,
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
        # Preparation may consume the admission window. Before persisting
        # ACTIVE we can safely re-admit: no executor or external effect exists.
        if int(deadline - time.monotonic()) < 1:
            return decline("RETRY_ADMISSION")
        save_checkpoint_file(claimed, path, expected_revision=revision)
        emit("OK", "ACTIVE claim persisted; no task completion asserted")
        emit("PLAN", "Invoke authorized local executor for one scoped unit")
        emit("WAIT_INTENT", "Executor may block; no independent host heartbeat is guaranteed")
        remaining = int(deadline - time.monotonic())
        if remaining < 1:
            # This process has not called invoke. Only release the claim if
            # its durable identity and the clean worktree still agree.
            _check_state_location(worktree, path.parent, expected_identity=identity)
            if (load_checkpoint_file(path) != claimed
                    or git(worktree, "rev-parse", "HEAD") != head
                    or git(worktree, "rev-parse", "--symbolic-full-name", "HEAD") != ref
                    or changes(worktree)):
                raise RuntimeError("Executor admission expired; reconcile ACTIVE task")
            released = advance_revision(claimed, claimed["checkpointRevision"])
            row = next(item for item in released["tasks"] if item["id"] == task["id"])
            row["state"] = "READY"
            # Retain the operation key and spent claim attempt. No executor
            # evidence or acceptance is invented, and no unknown effect is replayed.
            save_checkpoint_file(released, path, expected_revision=claimed["checkpointRevision"])
            emit("OK", "Unstarted clean claim released; original deadline retained")
            return {**decision, "action": "RETRY_ADMISSION", "terminal": False,
                    "budget": released["timeBudget"],
                    "checkpointRevision": released["checkpointRevision"],
                    "commitTimeoutSeconds": 0}
        _check_state_location(worktree, path.parent, expected_identity=identity)
        if load_checkpoint_file(path) != claimed:
            raise RuntimeError("Claim changed before executor invocation")
        token = _EXECUTOR_TIMEOUT.set(remaining)
        def local_wait(event):
            if report is None:
                emit_executor_wait(event)
            elif event["status"] != "WAIT_INTENT":
                # Preserve the event observation, not the later callback clock.
                report(event["status"], executor_wait_detail(event), event.get("observedAt"))
        report_token = _EXECUTOR_REPORT.set(local_wait)
        try:
            response = invoke(prompt, worktree)
        except Exception:
            emit("UNKNOWN", "Executor interrupted; ACTIVE claim retained for reconciliation")
            raise
        finally:
            _EXECUTOR_REPORT.reset(report_token)
            _EXECUTOR_TIMEOUT.reset(token)
        if time.monotonic() >= deadline:
            raise RuntimeError("Unit deadline expired; reconcile ACTIVE task")
        if (git(worktree, "rev-parse", "HEAD") != head
                or git(worktree, "rev-parse", "--symbolic-full-name", "HEAD") != ref):
            raise RuntimeError("Executor changed HEAD or branch")
        _check_state_location(worktree, path.parent, expected_identity=identity)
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
            subject, binding = _profile_commit_message(task, claimed["checkpointRevision"])
            commit_timeout = int(deadline - time.monotonic())
            if commit_timeout < 1:
                raise RuntimeError("Commit admission expired; reconcile ACTIVE task")
            git(worktree, "commit", "-m", subject, "-m", binding,
                timeout=commit_timeout)
            sha = git(worktree, "rev-parse", "HEAD")
            if git(worktree, "rev-parse", "HEAD^") != head:
                raise RuntimeError("Unexpected local commit parent")
        if changes(worktree) or git(worktree, "rev-parse", "--symbolic-full-name", "HEAD") != ref:
            raise RuntimeError("Local effect requires reconciliation")
        _check_state_location(worktree, path.parent, expected_identity=identity)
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
        emit("OK", ("Local commit " + sha if sha else "Observed no-change effect") + "; VERIFY, acceptance pending")
        emit("PLAN", "Independently verify the local effect before selecting another unit")
        return {**decision, "action": "VERIFY_REMOTE", "commitSha": sha,
                "checkpointRevision": updated["checkpointRevision"],
                "localEffect": "COMMIT" if sha else "NO_CHANGE"}


def _read_roadmap(path):
    """Bounded local config; do not accept duplicate JSON keys or special files."""
    fd = os.open(Path(path), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or not 1 <= before.st_size <= 1024 * 1024:
            raise ValueError("Expected bounded regular roadmap file")
        data = f.read(before.st_size + 1)
        after = os.fstat(f.fileno())
        if (len(data) != before.st_size or
                (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) !=
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
            raise ValueError("Roadmap changed during read")
    obj = json.loads(data, object_pairs_hook=_unique_json_object,
                     parse_constant=_reject_json_constant, parse_float=_finite_json_float)
    if not isinstance(obj, dict) or set(obj) != {"roadmap", "repairIds"}:
        raise ValueError("Expected explicit roadmap and repairIds")
    return obj


def emit_profile_status(status, detail, observed_at):
    ansi = sys.stderr.isatty() and "NO_COLOR" not in os.environ and os.environ.get("TERM") not in (None, "", "dumb")
    print(two_line_message(status, detail, observed_at=observed_at, ansi=ansi,
                          dark_background=os.environ.get("AUTOPILOT_DARK_BACKGROUND") == "1"),
          file=sys.stderr, flush=True)
    return True


class _ProfileArgumentParser(argparse.ArgumentParser):
    def __init__(self, *, clock, report, **kwargs):
        super().__init__(**kwargs)
        self._clock = clock
        self._report = report

    def error(self, _message):
        # Do not echo arbitrary arguments in the diagnostic.
        self._report("ERR", "Invalid or incomplete arguments; see --help", self._clock())
        self.exit(2)


def main(argv=None):
    parser = _ProfileArgumentParser(description=__doc__, clock=stamp, report=emit_profile_status)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--roadmap", type=Path, required=True)
    parser.add_argument("--execute", action="store_true",
                        help="Invoke the configured local executor; default only persists selection")
    parser.add_argument("--versions", type=int)
    parser.add_argument("--works", type=int)
    parser.add_argument("--tasks", type=int)
    parser.add_argument("--commits", type=int)
    parser.add_argument("--commit-seconds", type=int, default=DEFAULT_COMMIT_SECONDS)
    args = parser.parse_args(argv)
    try:
        emit_profile_status("PLAN", "Initialize local profile unit", stamp())
        cfg = _read_roadmap(args.roadmap)
        result = run_profile_unit(args.worktree, args.repo, args.checkpoint,
            roadmap=cfg["roadmap"], repair_ids=cfg["repairIds"], execute=args.execute,
            versions=args.versions, works=args.works, tasks=args.tasks, commits=args.commits,
            commit_seconds=args.commit_seconds, report=emit_profile_status)
    except (OSError, ValueError, RuntimeError) as exc:
        # Never echo the executor payload or private checkpoint contents.
        emit_profile_status("ERR", "Local profile operation stopped: " + type(exc).__name__, stamp())
        return 2
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
