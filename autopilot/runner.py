"""Bounded GitHub AutoPilot runner: explicit executor, checkpoint and evidence."""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
from time import sleep as _ci_sleep
import contextvars

from autopilot.concurrency import exclusive_file_lock, session_state_key
from autopilot.time_budget import DEFAULT_COMMAND_MINUTES, DEFAULT_COMMIT_SECONDS, start_budget
from autopilot.ci_wait import wait_for_ci
from autopilot.verbose import two_line_message
from autopilot.local_worker import run_local_worker
from autopilot.ci_diagnostics import diagnose_required_workflows

_EXECUTOR_TIMEOUT = contextvars.ContextVar('executor_timeout', default=DEFAULT_COMMIT_SECONDS)
_EXECUTOR_REPORT = contextvars.ContextVar('executor_report', default=None)


def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _emit_local_diagnostic(marker, body, observed_at):
    """Report transport failures separately from the work being observed."""
    stream = sys.stderr
    if stream is None:
        return
    # TTY probing is optional for host adapters that only support writing.
    # An unavailable probe selects plain output, not a dropped diagnostic.
    try:
        probe = getattr(stream, "isatty", None)
        is_terminal = callable(probe) and probe() is True
    except (OSError, ValueError, NotImplementedError):
        is_terminal = False
    ansi = is_terminal and "NO_COLOR" not in os.environ and os.environ.get("TERM") not in (None, "", "dumb")
    dark_background = os.environ.get("AUTOPILOT_DARK_BACKGROUND") == "1"
    message = two_line_message(marker, body, observed_at=observed_at, ansi=ansi,
                               dark_background=dark_background)
    # Choose the representation before writing so an encoding failure cannot
    # leave half a marker or trigger a duplicate write after a failed flush.
    fallback_encoding = None
    try:
        encoding = getattr(stream, "encoding", None)
        if isinstance(encoding, str):
            try:
                message.encode(encoding)
            except UnicodeEncodeError:
                fallback_encoding = encoding
        elif type(stream) is not io.StringIO:
            # An opaque sink may be strict ASCII, unlike a native in-memory buffer.
            fallback_encoding = "ascii"
    except (LookupError, OSError, ValueError, NotImplementedError):
        # A wrapper may support writing even though its codec metadata is stale
        # or unavailable. Use ASCII rather than risking a second write.
        fallback_encoding = "ascii"
    if fallback_encoding is not None:
        message = two_line_message(marker, body, observed_at=observed_at, ascii_only=True)
        message = message.encode(fallback_encoding, "backslashreplace").decode(fallback_encoding)
    try:
        # Keep the header, body and newline in one write. Some host sinks
        # forward writes but do not expose a separate flush operation.
        write = getattr(stream, "write", None)
        if not callable(write):
            return
        try:
            write(message + "\n")
        except NotImplementedError:
            # There is no usable diagnostic channel; do not retry an uncertain write.
            return
        flush = getattr(stream, "flush", None)
        if callable(flush):
            try:
                flush()
            except NotImplementedError:
                # A partially implemented adapter can still accept writes.
                pass
    except (OSError, ValueError):
        # An unavailable or closed diagnostic stream is not a worktree or CI outcome.
        pass


def emit_verification_start(phase):
    """Report a real verification boundary without claiming a result or pause."""
    detail = {
        "local_scope": "VERIFY: sprawdzanie lokalnego zakresu i stanu gałęzi",
        "staged_diff": "VERIFY: sprawdzanie zmian przed commitem",
        "ci_evidence": "VERIFY: odczyt wymaganych testów CI; wynik jeszcze niepotwierdzony",
    }[phase]
    try:
        observed_at = stamp()
    except (OSError, OverflowError):
        # A diagnostic observation must not substitute for the budget clock.
        observed_at = None
    _emit_local_diagnostic("ACTIVE", detail, observed_at)


def emit_ci_wait(event):
    """Flush two-line local telemetry; keep stdout machine-readable."""
    status = event["status"]
    marker = {"WAIT_INTENT":"WAIT_INTENT","WAITING":"WAIT","WAIT_FINISHED":"WAIT_END"}[status]
    detail = (" elapsed=" + str(event["waitingSeconds"]) + "s"
              if "waitingSeconds" in event else "")
    body = f"GitHub CI{detail}; nextCheckAt={event['nextCheckAt']}"
    if marker == "WAIT_INTENT":
        body += "; Zamierzam zrobić pauzę (odczyt CI)"
    elif marker == "WAIT":
        body += "; Jestem w stanie pauzy (odczyt CI)"
    elif marker == "WAIT_END":
        body += "; Pauza zakończona; CI result not yet verified"
    _emit_local_diagnostic(marker, body, event["observedAt"])


def executor_wait_detail(event):
    """Render the same observed child diagnostic for all local runners."""
    status = event["status"]
    body = "Local executor elapsed=" + str(event["elapsedSeconds"]) + "s"
    if status == "WAIT_END":
        body += "; process exited, worktree effect not yet verified"
    elif status == "WAIT":
        body += "; process running or exiting, no verified result"
    elif status == "ERR":
        body += "; error=" + event["errorCode"] + "; " + event["processState"]
        if event.get("recoveryRequired", True):
            body += "; reconcile effect before retry"
        else:
            body += "; no child admitted; reconcile any existing caller claim"
    else:
        body += "; local process admission"
    if "watchdogPhase" in event:
        body += ("; watchdog=" + event["watchdogPhase"]
                 + " quiet=" + str(event["quietSeconds"]) + "s"
                 + " remaining=" + str(event["remainingSeconds"]) + "s"
                 + " nextAction=" + event["nextAction"])
    return body


def emit_executor_wait(event):
    """Report a real child-process observation without echoing its output."""
    status = event["status"]
    body = executor_wait_detail(event)
    _emit_local_diagnostic(status, body, event.get("observedAt"))


DEFAULT_GIT_TIMEOUT_SECONDS = 60


class GitOperationTimeout(TimeoutError):
    """Unknown local Git outcome; reconcile before another mutation."""


def _run_git_process(cwd, *args, timeout=DEFAULT_GIT_TIMEOUT_SECONDS, **options):
    if type(timeout) is not int or not 1 <= timeout <= DEFAULT_COMMIT_SECONDS:
        raise ValueError("Invalid local Git timeout")
    try:
        return subprocess.run(["git", *args], cwd=cwd, timeout=timeout,
                              capture_output=True, **options)
    except subprocess.TimeoutExpired:
        # A timeout is not proof of no side effects; never replay a commit.
        # Do not expose command arguments or captured child output.
        raise GitOperationTimeout("Local Git operation timed out; reconcile effect") from None


def git(cwd, *args, timeout=DEFAULT_GIT_TIMEOUT_SECONDS):
    return _run_git_process(cwd, *args, check=True, text=True,
                            timeout=timeout).stdout.strip()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
            temp = f.name
            json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        if temp is not None:
            Path(temp).unlink(missing_ok=True)


def verify_repo(repo):
    if (not isinstance(repo, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
            or any(part in (".", "..") for part in repo.split("/"))):
        raise ValueError("Repository must have owner/name format")
    return repo


def changes(cwd):
    """Read literal paths, including both sides of renames/copies."""
    raw = _run_git_process(cwd, "status", "--porcelain=v1", "-z",
                           "--untracked-files=all", check=True).stdout
    if not raw:
        return []
    if not raw.endswith(b"\0"):
        raise ValueError("Incomplete Git status record")
    fields = iter(raw[:-1].split(b"\0"))
    paths = set()
    for field in fields:
        if len(field) < 4 or field[2:3] != b" ":
            raise ValueError("Invalid Git status record")
        status = field[:2]
        paths.add(field[3:].decode("utf-8"))
        if b"R" in status or b"C" in status:
            original = next(fields, b"")
            if not original:
                raise ValueError("Missing original Git path")
            paths.add(original.decode("utf-8"))
    return sorted(paths)


def _protected(path):
    normalized = path.casefold()
    return (normalized in {".github", ".git", ".gitignore"}
            or normalized.startswith((".github/", ".git/")))


def _nul_paths(cwd, *args):
    raw = _run_git_process(cwd, *args, check=True).stdout
    if not raw:
        return set()
    if not raw.endswith(b"\0"):
        raise ValueError("Incomplete Git path list")
    return {path.decode("utf-8") for path in raw[:-1].split(b"\0")}


def _stage_reviewed_paths(cwd, files):
    # A staged deletion or rename source is absent from both index and tree.
    # Retain it in the reviewed set, but do not pass it to git add again.
    indexed = _nul_paths(cwd, "ls-files", "-z", "--cached")
    candidates = [path for path in files if path in indexed
                  or (cwd / path).exists() or (cwd / path).is_symlink()]
    if candidates:
        git(cwd, "--literal-pathspecs", "add", "--", *candidates)
    staged = _nul_paths(cwd, "diff", "--cached", "--name-only", "--no-renames", "-z")
    if not staged or not staged <= set(files) or any(_protected(path) for path in staged):
        raise RuntimeError("Staged changes do not match reviewed path scope")


def _check_state_location(worktree, state, *, require_ignored=True, expected_identity=None):
    """Refuse to write private state into Git metadata or tracked worktree paths."""
    if state != state.resolve():
        raise ValueError("State directory identity changed")
    try:
        directory = state.lstat()
    except FileNotFoundError:
        if expected_identity is not None:
            raise ValueError("Original state directory disappeared") from None
        identity = None
    else:
        if (not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid()
                or directory.st_mode & 0o077):
            raise ValueError("State directory must be an owner-only directory")
        identity = (directory.st_dev, directory.st_ino)
        if expected_identity is not None and identity != expected_identity:
            raise ValueError("Original state directory was replaced")
    git_dir = Path(git(worktree, "rev-parse", "--absolute-git-dir")).resolve()
    common_dir = (worktree / git(worktree, "rev-parse", "--git-common-dir")).resolve()
    if state.is_relative_to(git_dir) or state.is_relative_to(common_dir):
        raise ValueError("State directory cannot be in Git metadata")
    # Protect even dry-run state and reject nonregular entries before writes.
    for name in ("report.json", "checkpoint.json", "runner.lock"):
        entry = state / name
        try:
            metadata = entry.lstat()
        except FileNotFoundError:
            metadata = None
        if metadata is not None and (not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1
                                     or metadata.st_uid != os.getuid() or metadata.st_mode & 0o077):
            raise ValueError("State entry must be a private regular file")
        if not state.is_relative_to(worktree):
            continue
        path = entry.relative_to(worktree).as_posix()
        if _protected(path):
            raise ValueError("State directory cannot be in protected paths")
        if path in _nul_paths(worktree, "--literal-pathspecs", "ls-files", "-z", "--cached", "--", path):
            raise ValueError("State entry cannot be tracked")
        if not require_ignored:
            continue
        status = _run_git_process(worktree, "check-ignore", "-q", "--", path).returncode
        if status != 0:
            raise ValueError("State files must be Git-ignored or outside the worktree")
    return identity


def invoke(prompt, cwd):
    exe = os.environ.get("AUTOPILOT_EXECUTOR", "")
    if not exe:
        raise RuntimeError("AUTOPILOT_EXECUTOR not configured; no AI work performed")
    if not Path(exe).is_absolute():
        raise ValueError("Executor must be an absolute path")
    reporter = _EXECUTOR_REPORT.get()
    if reporter is not None and os.name == "posix":
        output = run_local_worker([exe], prompt=prompt, cwd=cwd,
                                  timeout_seconds=_EXECUTOR_TIMEOUT.get(), on_event=reporter)
    else:
        p = subprocess.run([exe], input=prompt, cwd=cwd, text=True, capture_output=True,
                           timeout=_EXECUTOR_TIMEOUT.get(), check=True)
        output = p.stdout
    result = json.loads(output)
    if not isinstance(result, dict) or not isinstance(result.get("summary"), str) or not isinstance(result.get("changed"), bool):
        raise ValueError("Executor response must be JSON with summary:string and changed:boolean")
    return result


class LocalCIAdapter:
    """Explicit, authorized read-only CI transport. Never pushes a local commit."""
    def __init__(self, *, requirements, observe, read_ref):
        diagnose_required_workflows('0'*40, requirements=requirements, observations={})
        if not callable(observe) or not callable(read_ref):
            raise ValueError('CI adapter requires observation callbacks')
        self.requirements = {key: tuple(names) for key, names in requirements.items()}
        self.observe = observe
        self.read_ref = read_ref


class CIUnresolved(RuntimeError):
    def __init__(self, result):
        self.result = result
        super().__init__(result['state'])


class BudgetExhausted(RuntimeError):
    pass


def run(worktree, repo, task, passes=2, cycles=2, launches=2, dry_run=True, *, minutes=DEFAULT_COMMAND_MINUTES, commit_seconds=DEFAULT_COMMIT_SECONDS, ci_adapter=None):
    if ci_adapter is not None and not isinstance(ci_adapter, LocalCIAdapter):
        raise ValueError('Expected explicit LocalCIAdapter')
    if type(minutes) is not int or not 1 <= minutes <= 1440:
        raise ValueError('Invalid runner duration')
    if type(commit_seconds) is not int or not 1 <= commit_seconds <= DEFAULT_COMMIT_SECONDS:
        raise ValueError('Invalid commit duration')
    deadline = time.monotonic() + minutes * 60
    ci_budget = start_budget(stamp(), minutes=minutes) if ci_adapter is not None else None
    verify_repo(repo)
    if (any(type(n) is not int or not 1 <= n <= 8 for n in (passes, cycles, launches))
            or passes * cycles * launches > 16 or type(dry_run) is not bool):
        raise ValueError("Bounded runner requires 1–16 launches")
    if not isinstance(task, str) or not task.strip() or len(task) > 4000:
        raise ValueError("Task must contain 1–4000 characters")
    worktree = Path(worktree).resolve()
    git_dir = Path(git(worktree, "rev-parse", "--absolute-git-dir")).resolve()
    # Protect the actual worktree/index even when state directories differ.
    with exclusive_file_lock(git_dir / "autopilot-run"):
        return _run_locked(worktree, repo, task, passes, cycles, launches, dry_run, deadline, commit_seconds, ci_adapter, ci_budget)


def _run_locked(worktree, repo, task, passes, cycles, launches, dry_run, deadline, commit_seconds, ci_adapter, ci_budget):
    if changes(worktree):
        raise RuntimeError("Refusing to start with dirty worktree")
    start = git(worktree, "rev-parse", "HEAD")
    state = Path(os.environ.get("AUTOPILOT_STATE_DIR", str(worktree / ".autopilot-state"))).resolve()
    session = os.environ.get("AUTOPILOT_SESSION_ID")
    if session is not None:
        ref = git(worktree, "rev-parse", "--symbolic-full-name", "HEAD")
        state = state / session_state_key(repo, ref, session)
    report_path, checkpoint_path = state / "report.json", state / "checkpoint.json"
    total = passes * cycles * launches
    report = dict(repository=repo, task=task, started_at=stamp(), run_id=os.getenv("GITHUB_RUN_ID", "local"),
                  base_sha=start, planned=total, committed=0, dry_run=dry_run, status="running", results=[])
    try:
        initial_identity = _check_state_location(worktree, state, require_ignored=not dry_run)
        state.mkdir(parents=True, exist_ok=True, mode=0o700)
        identity = _check_state_location(worktree, state, require_ignored=not dry_run,
                                         expected_identity=initial_identity)
        if identity is None:
            raise ValueError("State directory was not established")
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        report.update(status="failed", error=f"Invalid state location: {exc}",
                      finished_at=stamp(), head_sha=start)
        return report
    # A shared report directory also needs exclusion across distinct worktrees.
    with exclusive_file_lock(state / "runner"):
        try:
            _check_state_location(worktree, state, require_ignored=not dry_run, expected_identity=identity)
        except (ValueError, OSError, subprocess.CalledProcessError) as exc:
            report.update(status="failed", error=f"Invalid state location: {exc}",
                          finished_at=stamp(), head_sha=start)
            return report
        # Never destroy the only evidence of a prior (possibly interrupted)
        # operation. A new execution needs a new, explicitly chosen namespace.
        if report_path.exists() or checkpoint_path.exists():
            report.update(status="blocked", reason="STATE_RECONCILIATION_REQUIRED",
                          finished_at=stamp(), head_sha=start)
            return report
        return _execute_locked(worktree, repo, task, passes, cycles, launches,
                               dry_run, state, report_path, checkpoint_path, report, deadline, commit_seconds, ci_adapter, ci_budget, identity)


def _execute_locked(worktree, repo, task, passes, cycles, launches,
                    dry_run, state, report_path, checkpoint_path, report, deadline, commit_seconds, ci_adapter, ci_budget, identity):
    start, total = report["base_sha"], report["planned"]
    write_json(report_path, report)
    try:
        for p in range(1, passes + 1):
            for c in range(1, cycles + 1):
                for l in range(1, launches + 1):
                    _check_state_location(worktree, state, require_ignored=not dry_run, expected_identity=identity)
                    if not dry_run and deadline - time.monotonic() <= 10:
                        raise BudgetExhausted('Session drain window reached')
                    head = git(worktree, "rev-parse", "HEAD")
                    prompt = (f"Repository: {repo}\nTask: {task}\nPass {p}; cycle {c}; launch {l}; HEAD {head}\n"
                              "Make one small useful change. Never modify .github, credentials, permissions, "
                              "billing or deployments. Never push, create a PR or invent test results. "
                              "Return JSON with summary:string, changed:boolean and tests:string.")
                    if dry_run:
                        entry = dict(pass_number=p, cycle=c, launch=l, status="dry-run", files=[], sha=None, tests="not-run")
                    else:
                        ref = git(worktree, "rev-parse", "--symbolic-full-name", "HEAD")
                        # Persist intention before the external effect; an
                        # interrupted executor is not automatically replayable.
                        write_json(checkpoint_path, dict(run_id=report["run_id"], base_sha=start,
                            head_sha=head, pass_number=p, cycle=c, launch=l,
                            phase="EXECUTOR_PENDING", recorded_at=stamp()))
                        unit_deadline = min(deadline - 10, time.monotonic() + commit_seconds)
                        available = int(unit_deadline - time.monotonic())
                        if available < 1:
                            raise BudgetExhausted('No executor time remains')
                        token = _EXECUTOR_TIMEOUT.set(available)
                        report_token = _EXECUTOR_REPORT.set(emit_executor_wait)
                        try:
                            response = invoke(prompt, worktree)
                        finally:
                            _EXECUTOR_REPORT.reset(report_token)
                            _EXECUTOR_TIMEOUT.reset(token)
                        if time.monotonic() >= unit_deadline:
                            raise BudgetExhausted('Executor exhausted unit budget; retain changes for review')
                        emit_verification_start("local_scope")
                        if (git(worktree, "rev-parse", "HEAD") != head
                                or git(worktree, "rev-parse", "--symbolic-full-name", "HEAD") != ref):
                            raise RuntimeError("Executor changed HEAD or branch outside runner")
                        _check_state_location(worktree, state, expected_identity=identity)
                        files = changes(worktree)
                        if bool(files) != response["changed"]:
                            raise RuntimeError("Reported changes do not match git status")
                        if any(_protected(f) for f in files):
                            raise RuntimeError("Executor modified protected configuration")
                        sha = None
                        if files:
                            emit_verification_start("staged_diff")
                            _stage_reviewed_paths(worktree, files)
                            git(worktree, "diff", "--cached", "--check")
                            summary = response["summary"].replace("\n", " ")[:65]
                            commit_timeout = int(unit_deadline - time.monotonic())
                            if commit_timeout < 1:
                                raise BudgetExhausted('Commit admission expired; retain staged changes')
                            git(worktree, "commit", "-m", f"autopilot: {summary}",
                                timeout=commit_timeout)
                            sha = git(worktree, "rev-parse", "HEAD")
                            report["committed"] += 1
                        entry = dict(pass_number=p, cycle=c, launch=l,
                                     status="committed" if sha else "no-change",
                                     summary=response["summary"], files=files, sha=sha,
                                     tests=str(response.get("tests", "not-run")),
                                     test_evidence="UNVERIFIED_EXECUTOR_REPORT")
                    report["results"].append(entry)
                    if not dry_run and ci_adapter is not None and sha:
                        tree = git(worktree, 'rev-parse', 'HEAD^{tree}')
                        def check_local():
                            if (git(worktree, 'rev-parse', 'HEAD') != sha
                                    or git(worktree, 'rev-parse', '--symbolic-full-name', 'HEAD') != ref
                                    or changes(worktree)):
                                raise RuntimeError('Local source changed during CI verification')
                        def read_ref(timeout):
                            check_local()
                            return ci_adapter.read_ref(repo, ref, timeout)
                        def persist_ci(snapshot):
                            _check_state_location(worktree, state, expected_identity=identity)
                            write_json(checkpoint_path, dict(run_id=report['run_id'], base_sha=start,
                                head_sha=sha, repository=repo, ref=ref, pass_number=p, cycle=c,
                                launch=l, phase='WAIT_CI', recorded_at=stamp(), ci=snapshot))
                            entry['ci'] = snapshot
                            write_json(report_path, report)
                        def bounded_timeout(timeout):
                            available = int(deadline - time.monotonic() - 10)
                            if available < 1:
                                raise TimeoutError('Monotonic session budget exhausted')
                            return min(timeout, available)
                        def pause(seconds):
                            if seconds >= deadline - time.monotonic() - 10:
                                raise BudgetExhausted('CI wait exceeds monotonic budget')
                            _ci_sleep(seconds)
                        emit_verification_start("ci_evidence")
                        result = wait_for_ci(expected_head=sha, expected_tree=tree,
                            requirements=ci_adapter.requirements, budget=ci_budget,
                            observe=lambda timeout: ci_adapter.observe(repo, ref, sha, bounded_timeout(timeout)),
                            read_ref=lambda timeout: read_ref(bounded_timeout(timeout)),
                            clock=stamp, sleep=pause, persist=persist_ci, on_wait=emit_ci_wait)
                        ci_budget = result['budget']
                        if result['state'] != 'CI_PASS':
                            raise CIUnresolved(result)
                        check_local()
                        entry['test_evidence'] = 'EXACT_REQUIRED_CI_PASS'
                    _check_state_location(worktree, state, require_ignored=not dry_run, expected_identity=identity)
                    write_json(checkpoint_path, dict(run_id=report["run_id"], base_sha=start, head_sha=git(worktree, "rev-parse", "HEAD"),
                                                     pass_number=p, cycle=c, launch=l, phase="RECORDED",
                                                     recorded_at=stamp()))
                    write_json(report_path, report)
        report["status"] = "completed" if dry_run or report["committed"] == total else "partial"
    except CIUnresolved as exc:
        report.update(status='partial', reason=exc.result['state'], next_action=exc.result['nextAction'])
    except BudgetExhausted as exc:
        report.update(status='partial', reason='TIME_END_OR_DRAIN', error=str(exc))
        if changes(worktree):
            report['warning'] = 'Dirty worktree retained for inspection (no automatic reset)'
    except Exception as exc:
        report["status"] = "failed"
        report["error"] = f"{type(exc).__name__}: {exc}"
        if changes(worktree):
            report["warning"] = "Dirty worktree retained for inspection (no automatic reset)"
    report["finished_at"] = stamp()
    report["head_sha"] = git(worktree, "rev-parse", "HEAD")
    try:
        _check_state_location(worktree, state, require_ignored=not dry_run, expected_identity=identity)
    except (ValueError, OSError, subprocess.CalledProcessError):
        report["status"] = "failed"
        report["state_warning"] = "Unsafe state location; final report returned without another file write"
        return report
    write_json(report_path, report)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--passes", type=int, default=2)
    parser.add_argument("--cycles", type=int, default=2)
    parser.add_argument("--launches", type=int, default=2)
    parser.add_argument("--worktree", type=Path, default=Path.cwd())
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--minutes", type=int, default=DEFAULT_COMMAND_MINUTES)
    parser.add_argument("--commit-seconds", type=int, default=DEFAULT_COMMIT_SECONDS)
    args = parser.parse_args()
    result = run(args.worktree, args.repo, args.task, args.passes, args.cycles, args.launches, args.dry_run, minutes=args.minutes, commit_seconds=args.commit_seconds)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["status"] == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
