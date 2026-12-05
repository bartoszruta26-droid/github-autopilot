"""Bounded synchronous local worker with real wait observations.

This controls only the explicitly configured local subprocess, not ChatGPT
or a remote integration. No independent service or background task is created.
"""
import math
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

_MAX_OUTPUT = 1024 * 1024


def run_local_worker(command, *, prompt, cwd, timeout_seconds, on_event,
                     interval_seconds=20):
    """Emit observed wait events while a local child is actually running.

    Output is private temporary storage, not exposed to telemetry. The caller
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
    if not isinstance(prompt, str) or len(prompt.encode("utf-8")) > _MAX_OUTPUT:
        raise ValueError("Invalid bounded executor input")
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 180:
        raise ValueError("Invalid local worker timeout")
    if (type(interval_seconds) not in (int,float) or not math.isfinite(interval_seconds)
            or not 0.02 <= interval_seconds <= 60 or not callable(on_event)):
        raise ValueError("Invalid observed wait interval")
    start = time.monotonic()
    deadline = start + timeout_seconds

    def emit(status, elapsed, **extra):
        on_event({"status":status,"elapsedSeconds":max(0,int(elapsed)),**extra})

    with tempfile.TemporaryFile() as stdin, tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        stdin.write(prompt.encode("utf-8"))
        stdin.seek(0)
        emit("WAIT_INTENT",0)
        if time.monotonic() >= deadline:
            raise TimeoutError("Local worker admission expired")
        process = subprocess.Popen(command, cwd=cwd, stdin=stdin, stdout=stdout,
                                   stderr=stderr, start_new_session=True)
        try:
            while True:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError("Local worker deadline expired; reconcile effect")
                try:
                    process.wait(timeout=min(interval_seconds,left))
                except subprocess.TimeoutExpired:
                    elapsed = time.monotonic() - start
                    if elapsed >= timeout_seconds:
                        raise TimeoutError("Local worker deadline expired; reconcile effect") from None
                    if (os.fstat(stdout.fileno()).st_size > _MAX_OUTPUT
                            or os.fstat(stderr.fileno()).st_size > _MAX_OUTPUT):
                        raise ValueError("Local executor output exceeds bounded read")
                    emit("WAIT",elapsed,processState="RUNNING_OR_EXITING")
                    continue
                break
            elapsed = time.monotonic() - start
            if elapsed >= timeout_seconds:
                raise TimeoutError("Local worker deadline expired; reconcile effect")
            if process.returncode:
                raise RuntimeError("Local executor returned nonzero status")
            if (os.fstat(stdout.fileno()).st_size > _MAX_OUTPUT
                    or os.fstat(stderr.fileno()).st_size > _MAX_OUTPUT):
                raise ValueError("Local executor output exceeds bounded read")
            stdout.seek(0)
            output = stdout.read(_MAX_OUTPUT+1)
            if len(output) > _MAX_OUTPUT:
                raise ValueError("Local executor output exceeds bounded read")
            result = output.decode("utf-8",errors="strict")
            emit("WAIT_END",elapsed,processState="EXITED")
            return result
        except BaseException:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    # No claim of successful cancellation; retain recovery duty.
                    raise RuntimeError("Local worker termination unconfirmed") from None
            raise
