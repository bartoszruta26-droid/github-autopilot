"""Bounded synchronous local worker with real wait observations.

This controls only the explicitly configured local subprocess, not ChatGPT
or a remote integration. No independent service or background task is created.
"""
import math
from datetime import datetime, timezone
import os
from pathlib import Path
import signal
import selectors
import subprocess
import tempfile
import time
from autopilot.time_budget import DEFAULT_COMMIT_SECONDS

_MAX_OUTPUT = 1024 * 1024


def local_watchdog_observation(*, started, last_activity, now, deadline):
    """Diagnose actual monotonic observations, not semantic task progress."""
    if (any(type(v) not in (int, float) or not math.isfinite(v)
            for v in (started, last_activity, now, deadline))
            or not started <= last_activity <= now or deadline <= started):
        raise ValueError("Invalid local watchdog observation")
    quiet = now - last_activity
    remaining = max(0, deadline - now)
    if not remaining:
        phase, action = "DEADLINE", "TERMINATE_AND_RECONCILE"
    elif quiet >= 120:
        phase, action = "CHECKPOINT", "PRESERVE_AND_REVIEW"
    elif quiet >= 60:
        phase, action = "RECOVERY", "REVIEW_FALLBACK"
    elif quiet >= 30:
        phase, action = "STALL", "DIAGNOSE_LOCAL_PROCESS"
    elif quiet >= 20:
        phase, action = "WATCH", "INSPECT_STATE"
    elif quiet >= 10:
        phase, action = "SLOW", "OBSERVE_STATE"
    else:
        phase, action = "ACTIVE", "OBSERVE_STATE"
    return {"watchdogPhase": phase, "nextAction": action,
            "elapsedSeconds": int(now-started),
            "quietSeconds": int(quiet),
            "remainingSeconds": math.ceil(remaining),
            "semanticProgressVerified": False}


def run_local_worker(command, *, prompt, cwd, timeout_seconds, on_event,
                     interval_seconds=10):
    """Emit observed wait events while a local child is actually running.

    Output is drained through bounded private pipes, not exposed to telemetry. The caller
    owns authorization and reconciliation. The POSIX process group is killed
    on a timeout or callback failure; escaped descendants are not guaranteed
    to be controlled. No result certifies a worktree effect or CI.
    """
    if os.name != "posix":
        raise RuntimeError("Observed local worker requires POSIX process control")
    if (not isinstance(command, (list, tuple)) or not command
            or any(not isinstance(x, str) or "\x00" in x for x in command)
            or not Path(command[0]).is_absolute()):
        raise ValueError("Expected explicit absolute executor command")
    if not isinstance(prompt, str):
        raise ValueError("Invalid bounded executor input")
    prompt_bytes = prompt.encode("utf-8")
    if len(prompt_bytes) > _MAX_OUTPUT:
        raise ValueError("Invalid bounded executor input")
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= DEFAULT_COMMIT_SECONDS:
        raise ValueError("Invalid local worker timeout")
    if (type(interval_seconds) not in (int,float) or not math.isfinite(interval_seconds)
            or not 0.02 <= interval_seconds <= 60 or not callable(on_event)):
        raise ValueError("Invalid observed wait interval")
    start = time.monotonic()
    deadline = start + timeout_seconds
    last_activity = start
    callback_failed = False

    def emit(status, now, **extra):
        nonlocal callback_failed
        row = local_watchdog_observation(started=start, last_activity=last_activity,
                                         now=now, deadline=deadline)
        row.update(status=status, observedAt=datetime.now(timezone.utc).isoformat(),
                   **extra)
        try:
            on_event(row)
        except BaseException:
            callback_failed = True
            raise

    with tempfile.TemporaryFile() as stdin:
        # Pass the same validated UTF-8 bytes to the child without re-encoding.
        stdin.write(prompt_bytes)
        del prompt_bytes
        stdin.seek(0)
        emit("WAIT_INTENT",time.monotonic())
        # Admission can expire during the observer call, before any launch.
        now = time.monotonic()
        if now >= deadline:
            try:
                emit("ERR", now, errorCode="ADMISSION_EXPIRED",
                     processState="NOT_STARTED", recoveryRequired=False)
            except Exception:
                pass
            raise TimeoutError("Local worker admission expired")
        try:
            process = subprocess.Popen(command, cwd=cwd, stdin=stdin,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       bufsize=0, start_new_session=True)
        except Exception:
            # A failed launch call is not a returned process handle. Do not
            # claim a worktree effect is absent or echo the exception payload.
            try:
                emit("ERR", time.monotonic(), errorCode="LAUNCH_FAILED",
                     processState="LAUNCH_UNCONFIRMED", recoveryRequired=True)
            except Exception:
                pass
            raise
        output = bytearray()
        sizes = {"stdout":0,"stderr":0}
        next_emission = start + interval_seconds
        try:
            with process.stdout, process.stderr, selectors.DefaultSelector() as selector:
                for name, stream in (("stdout",process.stdout),("stderr",process.stderr)):
                    os.set_blocking(stream.fileno(),False)
                    selector.register(stream,selectors.EVENT_READ,name)
                # Do not reap the leader before both pipes close. Descendants
                # retaining the pipes remain subject to the same deadline.
                while True:
                    now = time.monotonic()
                    left = deadline - now
                    if left <= 0:
                        raise TimeoutError("Local worker deadline expired; reconcile effect")
                    if now >= next_emission:
                        emit("WAIT",now,processState="RUNNING_OR_EXITING")
                        # Schedule from completion of the actual observer call.
                        # A slow observer must not create an immediate heartbeat
                        # backlog that starves pipe draining or process checks.
                        next_emission = time.monotonic() + interval_seconds
                        continue
                    wait = min(left,next_emission-now)
                    if selector.get_map():
                        for key, _ in selector.select(wait):
                            try:
                                chunk = os.read(key.fd,min(65536,_MAX_OUTPUT-sizes[key.data]+1))
                            except BlockingIOError:
                                continue
                            if not chunk:
                                selector.unregister(key.fileobj)
                                continue
                            last_activity = time.monotonic()
                            sizes[key.data] += len(chunk)
                            if sizes[key.data] > _MAX_OUTPUT:
                                raise ValueError("Local executor output exceeds bounded read")
                            if key.data == "stdout":
                                output.extend(chunk)
                    else:
                        try:
                            process.wait(timeout=wait)
                        except subprocess.TimeoutExpired:
                            continue
                        break
                elapsed = time.monotonic() - start
                if elapsed >= timeout_seconds:
                    raise TimeoutError("Local worker deadline expired; reconcile effect")
                if process.returncode:
                    raise RuntimeError("Local executor returned nonzero status")
                result = output.decode("utf-8",errors="strict")
                completed_at = time.monotonic()
                if completed_at >= deadline:
                    raise TimeoutError("Local worker deadline expired during decoding; reconcile effect")
                emit("WAIT_END",completed_at,processState="EXITED")
                if time.monotonic() >= deadline:
                    raise TimeoutError("Local worker reporting exceeded deadline; reconcile effect")
                return result
        except BaseException as exc:
            termination = "LEADER_REAPED"
            if process.returncode is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except OSError:
                    # Do not replace the first failure with a cleanup error
                    # or claim the whole process group was stopped.
                    termination = "TERMINATION_UNCONFIRMED"
                try:
                    process.wait(timeout=2)
                except (OSError, subprocess.TimeoutExpired):
                    termination = "TERMINATION_UNCONFIRMED"
            # Failure telemetry is advisory. Never let a failing observer mask
            # the original error or claim that the worktree effect is absent.
            if not callback_failed and isinstance(exc, Exception):
                code = ("DEADLINE" if isinstance(exc, TimeoutError) else
                        "OUTPUT_INVALID" if isinstance(exc, (ValueError, UnicodeError)) else
                        "EXECUTOR_FAILED")
                try:
                    emit("ERR",time.monotonic(),errorCode=code,
                         processState=termination, recoveryRequired=True)
                except Exception:
                    pass
            if termination == "TERMINATION_UNCONFIRMED":
                raise RuntimeError("Local worker termination unconfirmed") from exc
            raise
