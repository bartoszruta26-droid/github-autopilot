"""Experimental pure APNC1 adapter, strict parity and no hidden execution retries.

Only explicitly authorized local binaries pinned by SHA-256 are eligible.
Private copy prevents pathname substitution after verification. Not a sandbox
against a malicious authorized executable, same-user processes or dependencies.
"""
import hashlib
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import tempfile
from autopilot.native_identity import MAX_INPUT, canonicalize_frame_memoized

MAX_BINARY_BYTES=32*1024*1024

class NativeProcessError(RuntimeError):
    pass

def _snapshot(path, digest):
    if not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}",digest):
        raise ValueError("Pinned binary digest required")
    p=Path(path)
    initial=p.lstat()
    if not stat.S_ISREG(initial.st_mode) or not 1<=initial.st_size<=MAX_BINARY_BYTES:
        raise ValueError("Bounded regular binary required")
    def identity(info):
        return (info.st_dev,info.st_ino,info.st_mode,info.st_size,info.st_mtime_ns,info.st_ctime_ns)
    # Once a file has been observed, disappearance is a failed snapshot,
    # not an absent optional backend eligible for fallback.
    try:
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as stream:
            before=os.fstat(stream.fileno())
            if identity(initial)!=identity(before):
                raise ValueError("Native binary changed before snapshot")
            data=stream.read(before.st_size+1)
            after=os.fstat(stream.fileno())
            current=p.lstat()
    except FileNotFoundError as exc:
        raise ValueError("Native binary disappeared during snapshot") from exc
    if (len(data)!=before.st_size or identity(before)!=identity(after)
        or identity(before)!=identity(current)
        or hashlib.sha256(data).hexdigest()!=digest):
        raise ValueError("Native binary integrity mismatch")
    return data

def _execute(path,frame,timeout):
    # Fixed output files, no unbounded pipe capture. Child RLIMIT_FSIZE bounds
    # writes before direct exec. The trusted launcher imports no user modules.
    launcher=Path(__file__).with_name("native_process_worker.py").resolve(strict=True)
    with tempfile.TemporaryFile() as output,tempfile.TemporaryFile() as error:
        with subprocess.Popen([sys.executable,"-I",str(launcher),str(path)],
                stdin=subprocess.PIPE,stdout=output,stderr=error,start_new_session=True,
                cwd=str(path.parent),env={"LANG":"C","LC_ALL":"C","PATH":"/usr/bin:/bin"}) as r:
            try:
                r.communicate(input=frame,timeout=timeout)
            except BaseException:
                # The child has a dedicated process group. Kill it before
                # reaping the launcher on timeout or caller interruption.
                # This does not confine a trusted program that creates new sessions.
                try:
                    os.killpg(r.pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
                finally:
                    r.kill()
                    r.communicate()
                raise
        output.seek(0)
        data=output.read(MAX_INPUT+1)
        if len(data)>MAX_INPUT:
            raise NativeProcessError("Native output exceeds bound")
        return r.returncode,data

def dispatch(frame,*,binary=None,expected_sha256=None,authorized=False,timeout_seconds=10):
    if type(timeout_seconds) is not int or not 1<=timeout_seconds<=30:
        raise ValueError("Timeout outside 1..30 seconds")
    expected=canonicalize_frame_memoized(frame)
    if binary is None:
        if expected_sha256 is not None: raise ValueError("Digest without binary")
        return expected,{"backend":"python","reason":"NOT_CONFIGURED"}
    if authorized is not True:
        raise PermissionError("Trusted local executable not authorized")
    if not isinstance(expected_sha256,str) or not re.fullmatch(r"[a-f0-9]{64}",expected_sha256):
        raise ValueError("Pinned binary digest required")
    if not sys.platform.startswith("linux"):
        return expected,{"backend":"python","reason":"UNSUPPORTED_EXECUTOR"}
    try:
        raw=_snapshot(binary,expected_sha256)
    except FileNotFoundError:
        return expected,{"backend":"python","reason":"NATIVE_UNAVAILABLE"}
    except OSError as exc:
        raise NativeProcessError("Native snapshot failed") from exc
    with tempfile.TemporaryDirectory(prefix="ap-native-") as tmp:
        path=Path(tmp)/"verified-native"
        with path.open("xb") as stream:
            stream.write(raw)
        path.chmod(0o500)
        try:
            status,out=_execute(path,frame,timeout_seconds)
        except (subprocess.TimeoutExpired,OSError) as exc:
            raise NativeProcessError("Native execution failed or timed out") from exc
    if status!=0 or out!=expected:
        raise NativeProcessError("Native status or reference output mismatch")
    return out,{"backend":"native-process","reason":"REFERENCE_MATCH"}
