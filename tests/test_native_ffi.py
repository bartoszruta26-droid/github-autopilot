"""FFI boundary tests. Libraries are supplied by the isolated experiment CI."""
import ctypes
import hashlib
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from autopilot.native_ffi import NativeIdentity

class FfiBoundaryTests(unittest.TestCase):
    def test_digest_rejected_before_loading(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"untrusted.so"
            p.write_bytes(b"fixture")
            with patch("ctypes.CDLL") as load:
                with self.assertRaises(ValueError):
                    NativeIdentity(p,expected_sha256="0"*64)
                load.assert_not_called()

    def test_abi_mismatch_rejected(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"fixture.so"
            p.write_bytes(b"fixture")
            with patch("ctypes.CDLL") as load:
                load.return_value.apnc_abi_version.return_value=99
                with self.assertRaises(ValueError):
                    NativeIdentity(p,expected_sha256=hashlib.sha256(p.read_bytes()).hexdigest())

    def test_adapter_bounds_and_status(self):
        obj=NativeIdentity.__new__(NativeIdentity)
        def fake(frame,n,output,capacity,written,reuse):
            self.assertEqual(frame,b"APNC1\n")
            self.assertEqual(n,capacity)
            ctypes.memmove(output,frame,n)
            ctypes.cast(written,ctypes.POINTER(ctypes.c_size_t))[0]=n
            return 0
        obj.call=fake
        self.assertEqual(obj.canonicalize(b"APNC1\n"),b"APNC1\n")
        with self.assertRaises(ValueError): obj.canonicalize(b"x"*1048577)
        with self.assertRaises(TypeError): obj.canonicalize(b"APNC1\n",reuse=1)
        obj.call=lambda *args:2
        with self.assertRaises(ValueError): obj.canonicalize(b"bad")
        obj.call=lambda *args:3
        with self.assertRaises(RuntimeError): obj.canonicalize(b"bad")

    def test_exact_copy_avoids_materializing_unused_output_capacity(self):
        obj=NativeIdentity.__new__(NativeIdentity)
        def fake(frame,n,output,capacity,written,reuse):
            ctypes.memmove(output,b"APNC1\n",6)
            ctypes.cast(written,ctypes.POINTER(ctypes.c_size_t))[0]=6
            return 0
        obj.call=fake
        with patch("ctypes.string_at",wraps=ctypes.string_at) as copy:
            self.assertEqual(obj.canonicalize(b"APNC1\n"+b"x"*4096),b"APNC1\n")
            self.assertEqual(copy.call_args.args[1],6)

    def test_workspace_is_bounded_wiped_and_single_call(self):
        from autopilot.native_ffi import FfiWorkspace
        obj=NativeIdentity.__new__(NativeIdentity)
        w=FfiWorkspace(obj,capacity=32)
        def fake(frame,n,output,capacity,written,reuse):
            ctypes.memmove(output,frame,n)
            ctypes.cast(written,ctypes.POINTER(ctypes.c_size_t))[0]=n
            with self.assertRaisesRegex(RuntimeError,"already in use"):
                w.canonicalize(frame)
            with self.assertRaisesRegex(RuntimeError,"already in use"):
                w.close()
            return 0
        obj.call=fake
        result=w.canonicalize(b"APNC1\n")
        self.assertEqual(result,b"APNC1\n")
        self.assertEqual(w._buffer.raw,b"\0"*32)
        with self.assertRaises(ValueError): w.canonicalize(b"x"*33)
        def fail(frame,n,output,capacity,written,reuse):
            ctypes.memmove(output,b"secret",6)
            return 3
        obj.call=fail
        with self.assertRaises(RuntimeError): w.canonicalize(b"APNC1\n")
        self.assertEqual(w._buffer.raw,b"\0"*32)
        w.close()
        with self.assertRaisesRegex(RuntimeError,"closed"):
            w.canonicalize(b"APNC1\n")
        for size in (0,True,1048577):
            with self.assertRaises(ValueError): FfiWorkspace(obj,capacity=size)

    def test_benchmark_closes_workspace_on_failed_comparison(self):
        from autopilot.native_ffi_compare import benchmark
        from unittest.mock import Mock
        workspace=Mock()
        workspace.canonicalize.return_value=b"wrong"
        with patch("autopilot.native_ffi_compare.FfiWorkspace",return_value=workspace):
            with self.assertRaisesRegex(RuntimeError,"Timed FFI output mismatch"):
                benchmark({"broken":lambda frame:b"wrong"},3,3,16,7,asm=Mock())
        workspace.close.assert_called_once_with()

    def test_adapter_rejects_malformed_success_without_out_of_bounds_read(self):
        obj=NativeIdentity.__new__(NativeIdentity)
        frame=b"APNC1\n"+b"x"*16
        def fake(status, length, payload=b""):
            def call(frame,n,output,capacity,written,reuse):
                if payload:
                    ctypes.memmove(output,payload,len(payload))
                ctypes.cast(written,ctypes.POINTER(ctypes.c_size_t))[0]=length
                return status
            return call
        for status,length in ((0,0),(0,5),(0,len(frame)+1),(2,1),(3,0)):
            obj.call=fake(status,length)
            with self.subTest(status=status,length=length),patch("ctypes.string_at") as copy:
                with self.assertRaises(RuntimeError):
                    obj.canonicalize(frame)
                copy.assert_not_called()
        for payload in (b"BAD00\n",b"APNC1\nX"):
            obj.call=fake(0,len(payload),payload)
            with self.assertRaisesRegex(RuntimeError,"malformed frame"):
                obj.canonicalize(frame)


    def test_verified_primary_library_is_loaded_from_private_snapshot(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"fixture.so"
            original=b"trusted fixture"
            p.write_bytes(original)
            loaded=[]
            with patch("ctypes.CDLL") as load:
                load.return_value.apnc_abi_version.return_value=1
                def inspect(path):
                    copy=Path(path)
                    self.assertNotEqual(copy,p)
                    self.assertEqual(copy.read_bytes(),original)
                    self.assertEqual(copy.stat().st_mode & 0o777,0o500)
                    p.write_bytes(b"replaced original")
                    loaded.append(copy)
                    return load.return_value
                load.side_effect=inspect
                NativeIdentity(p,expected_sha256=hashlib.sha256(original).hexdigest())
            self.assertEqual(len(loaded),1)
            self.assertFalse(loaded[0].exists())

    def test_link_and_oversized_library_rejected_before_loading(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"fixture.so"
            p.write_bytes(b"fixture")
            link=p.with_name("link.so")
            link.symlink_to(p)
            digest=hashlib.sha256(p.read_bytes()).hexdigest()
            with patch("ctypes.CDLL") as load:
                with self.assertRaises(ValueError):
                    NativeIdentity(link,expected_sha256=digest)
                with patch("autopilot.native_process_adapter.MAX_BINARY_BYTES",1):
                    with self.assertRaises(ValueError):
                        NativeIdentity(p,expected_sha256=digest)
                load.assert_not_called()
