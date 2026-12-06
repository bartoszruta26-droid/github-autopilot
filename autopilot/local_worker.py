"""Bounded synchronous local worker with real wait observations.

This controls only the explicitly configured local subprocess, not ChatGPT
or a remote integration. No independent service or background task is created.
"""
import math
import os
from pathlib import Path
import signal
import selectors
import subprocess
import tempfile
import time

_MAX_OUTPUT = 1024 * 1024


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

    with tempfile.TemporaryFile() as stdin:
        stdin.write(prompt.encode("utf-8"))
        stdin.seek(0)
        emit("WAIT_INTENT",0)
        if time.monotonic() >= deadline:
            raise TimeoutError("Local worker admission expired")
        process = subprocess.Popen(command, cwd=cwd, stdin=stdin,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   bufsize=0, start_new_session=True)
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
                        emit("WAIT",now-start,processState="RUNNING_OR_EXITING")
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
                emit("WAIT_END",elapsed,processState="EXITED")
                return result
        except BaseException:
            if process.returncode is None:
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
