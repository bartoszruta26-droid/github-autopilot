import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import subprocess
from autopilot.native_identity import MAGIC
from autopilot.native_process_adapter import dispatch, NativeProcessError

class NativeProcessAdapterTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.binary=Path(tmp.name)/"native"
        self.binary.write_bytes(b"synthetic executable")
        self.sha=hashlib.sha256(self.binary.read_bytes()).hexdigest()
    def call(self,**kw):
        return dispatch(MAGIC,binary=self.binary,expected_sha256=self.sha,authorized=True,**kw)
    def test_explicit_cpu_fallback_when_unconfigured(self):
        self.assertEqual(dispatch(MAGIC),(MAGIC,{"backend":"python","reason":"NOT_CONFIGURED"}))
    def test_missing_native_fallback(self):
        self.binary.unlink()
        self.assertEqual(self.call()[1]["reason"],"NATIVE_UNAVAILABLE")
    def test_permission_and_integrity_do_not_fallback(self):
        with self.assertRaises(PermissionError):
            dispatch(MAGIC,binary=self.binary,expected_sha256=self.sha)
        with self.assertRaises(ValueError):
            dispatch(MAGIC,binary=self.binary,expected_sha256="0"*64,authorized=True)
    def test_exact_native_result(self):
        with patch("autopilot.native_process_adapter._execute",return_value=(0,MAGIC)) as run:
            self.assertEqual(self.call(),(MAGIC,{"backend":"native-process","reason":"REFERENCE_MATCH"}))
            run.assert_called_once()
    def test_invalid_or_failed_result_never_hidden(self):
        for result in ((0,b"wrong"),(2,b""),(3,b""),(-9,b"")):
            with patch("autopilot.native_process_adapter._execute",return_value=result) as run:
                with self.assertRaises(NativeProcessError): self.call()
                run.assert_called_once()
    def test_timeout_not_retried_or_hidden(self):
        with patch("autopilot.native_process_adapter._execute",side_effect=subprocess.TimeoutExpired("fixture",1)) as run:
            with self.assertRaises(NativeProcessError): self.call()
            run.assert_called_once()
    def test_invalid_frame_and_limits(self):
        with self.assertRaises(ValueError): dispatch(b"invalid")
        for value in (0,True,31):
            with self.assertRaises(ValueError): self.call(timeout_seconds=value)
    def test_symlink_never_used_as_fallback(self):
        target=self.binary.with_name("link")
        target.symlink_to(self.binary)
        with self.assertRaises(ValueError):
            dispatch(MAGIC,binary=target,expected_sha256=self.sha,authorized=True)

    def test_execute_timeout_terminates_isolated_process_group(self):
        from autopilot.native_process_adapter import _execute
        from unittest.mock import MagicMock
        import signal
        proc=MagicMock()
        proc.pid=4321
        proc.communicate.side_effect=[subprocess.TimeoutExpired("fixture",1),(None,None)]
        with patch("autopilot.native_process_adapter.subprocess.Popen") as popen, \
             patch("autopilot.native_process_adapter.os.killpg") as killpg:
            popen.return_value.__enter__.return_value=proc
            with self.assertRaises(subprocess.TimeoutExpired):
                _execute(self.binary,MAGIC,1)
            self.assertTrue(popen.call_args.kwargs["start_new_session"])
            killpg.assert_called_once_with(4321,signal.SIGKILL)
            proc.kill.assert_called_once()
            self.assertEqual(proc.communicate.call_count,2)


    def test_disappearance_after_initial_observation_is_not_fallback(self):
        from autopilot.native_process_adapter import _snapshot
        with patch("autopilot.native_process_adapter.os.open",side_effect=FileNotFoundError):
            with self.assertRaisesRegex(ValueError,"disappeared"):
                _snapshot(self.binary,self.sha)

    def test_replacement_before_open_with_identical_bytes_is_rejected(self):
        from autopilot.native_process_adapter import _snapshot
        import os
        replacement=self.binary.with_name("replacement")
        replacement.write_bytes(self.binary.read_bytes())
        real_open=os.open
        def replace(path,flags):
            replacement.replace(path)
            return real_open(path,flags)
        with patch("autopilot.native_process_adapter.os.open",side_effect=replace):
            with self.assertRaisesRegex(ValueError,"changed before"):
                _snapshot(self.binary,self.sha)

    @unittest.skipUnless(hasattr(__import__("os"),"mkfifo"),"FIFO unavailable")
    def test_fifo_rejected_before_descriptor_open(self):
        import os
        from autopilot.native_process_adapter import _snapshot
        self.binary.unlink()
        os.mkfifo(self.binary)
        with patch("autopilot.native_process_adapter.os.open") as opened:
            with self.assertRaises(ValueError):
                _snapshot(self.binary,self.sha)
            opened.assert_not_called()
