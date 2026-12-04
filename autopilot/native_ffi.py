"""Opt-in APNC1 FFI experiment, not a production plugin runtime.

Only load an explicitly trusted, locally built library with a pinned digest.
Native code runs inside this process; the digest is identity, not a sandbox.
"""
import ctypes
import hashlib
from pathlib import Path
from autopilot.native_identity import MAX_INPUT, canonicalize_frame_memoized

class NativeIdentity:
    def __init__(self, path, *, expected_sha256):
        path=Path(path).resolve(strict=True)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=expected_sha256:
            raise ValueError("Native library digest mismatch")
        self.lib=ctypes.CDLL(str(path))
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
        written=ctypes.c_size_t()
        status=self.call(frame,len(frame),output,len(frame),ctypes.byref(written),int(reuse))
        if status==2 and written.value==0:
            raise ValueError("Invalid APNC1 frame")
        if status!=0 or not 0< written.value<=len(frame):
            raise RuntimeError("Native ABI failed")
        return output.raw[:written.value]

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
