"""Opt-in APNC1 FFI experiment, not a production plugin runtime.

Only load an explicitly trusted, locally built library with a pinned digest.
Native code runs inside this process; the digest is identity, not a sandbox.
"""
import ctypes
import sys
import tempfile
import threading
from pathlib import Path
from autopilot.native_process_adapter import _snapshot
from autopilot.native_identity import MAGIC, MAX_INPUT, canonicalize_frame_memoized

class NativeIdentity:
    def __init__(self, path, *, expected_sha256):
        if not sys.platform.startswith("linux"):
            raise ValueError("Verified FFI snapshot supported only on Linux")
        # Private snapshot binds the actual loaded primary library to the digest.
        # Dependencies and same-user processes remain outside this guarantee.
        raw=_snapshot(path,expected_sha256)
        with tempfile.TemporaryDirectory(prefix="ap-ffi-") as directory:
            copy=Path(directory)/"verified.so"
            with copy.open("xb") as stream:
                stream.write(raw)
            copy.chmod(0o500)
            self.lib=ctypes.CDLL(str(copy))
        # Linux retains the mapped shared object after its pathname is unlinked.
        # Only the self-contained experimental libraries are supported here.
        version=self.lib.apnc_abi_version
        version.argtypes=[]
        version.restype=ctypes.c_uint32
        if version()!=1:
            raise ValueError("Unsupported native ABI")
        self.call=self.lib.apnc_canonicalize
        self.call.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,
                            ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t),ctypes.c_uint32]
        self.call.restype=ctypes.c_int32

    def canonicalize(self, frame, *, reuse=True):
        if type(frame) is not bytes or len(frame)>MAX_INPUT:
            raise ValueError("Invalid APNC1 frame")
        if type(reuse) is not bool:
            raise TypeError("reuse must be bool")
        # No retained pointers; independent writable output, bounded capacity.
        # ctypes holds the input bytes alive during the synchronous call.
        output=ctypes.create_string_buffer(max(1,len(frame)))
        return self._invoke(frame,output,reuse=reuse,exact_copy=True)

    def _invoke(self,frame,output,*,reuse,exact_copy):
        """Internal trusted buffer boundary; never return a view of native memory."""
        written=ctypes.c_size_t()
        status=self.call(frame,len(frame),output,len(frame),ctypes.byref(written),int(reuse))
        if status==2 and written.value==0:
            raise ValueError("Invalid APNC1 frame")
        if status!=0 or not len(MAGIC)<=written.value<=len(frame):
            raise RuntimeError("Native ABI failed")
        result=ctypes.string_at(output,written.value) if exact_copy else output.raw[:written.value]
        if not result.startswith(MAGIC) or not result.endswith(b"\n"):
            raise RuntimeError("Native ABI returned malformed frame")
        return result

def reference_checked(native, frame, *, reuse=True):
    """Compare acceptance and outputs for bounded frames; fail closed."""
    if type(frame) is not bytes or len(frame)>MAX_INPUT:
        raise ValueError("Invalid APNC1 frame")
    if type(reuse) is not bool:
        raise TypeError("reuse must be bool")
    try:
        expected=canonicalize_frame_memoized(frame)
    except ValueError:
        try:
            native.canonicalize(frame,reuse=reuse)
        except ValueError:
            pass
        else:
            raise RuntimeError("Native accepted invalid reference frame")
        raise
    try:
        result=native.canonicalize(frame,reuse=reuse)
    except ValueError as exc:
        raise RuntimeError("Native rejected valid reference frame") from exc
    if result!=expected:
        raise RuntimeError("Native output mismatch")
    return result

class FfiWorkspace:
    """Explicit experimental, single-call workspace with bounded retained capacity.

    The buffer is zeroed in a finally block after each call, including native
    errors. This is not a guarantee of erasing other Python/native copies.
    A workspace belongs to one trusted caller; never share across auth scopes.
    """
    def __init__(self,native,*,capacity):
        if type(capacity) is not int or not 1<=capacity<=MAX_INPUT:
            raise ValueError("Invalid workspace capacity")
        self._native=native
        self._capacity=capacity
        self._buffer=ctypes.create_string_buffer(capacity)
        self._lock=threading.Lock()
        self._closed=False

    def canonicalize(self,frame,*,reuse=True):
        if type(frame) is not bytes or len(frame)>self._capacity:
            raise ValueError("Invalid workspace frame")
        if type(reuse) is not bool:
            raise TypeError("reuse must be bool")
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("Workspace already in use")
        try:
            if self._closed:
                raise RuntimeError("Workspace closed")
            return self._native._invoke(frame,self._buffer,reuse=reuse,exact_copy=True)
        finally:
            ctypes.memset(self._buffer,0,self._capacity)
            self._lock.release()

    def close(self):
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("Workspace already in use")
        try:
            ctypes.memset(self._buffer,0,self._capacity)
            self._closed=True
        finally:
            self._lock.release()
