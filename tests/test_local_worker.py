import os
from pathlib import Path
import sys
import tempfile
import unittest
from autopilot.local_worker import run_local_worker


@unittest.skipUnless(os.name == "posix", "POSIX process control required")
class LocalWorkerTests(unittest.TestCase):
    def run_child(self, code, **kw):
        self.events = []
        with tempfile.TemporaryDirectory() as cwd:
            return run_local_worker([sys.executable,"-c",code], **{
                "prompt":"input","cwd":Path(cwd),"timeout_seconds":3,
                "interval_seconds":0.05,"on_event":self.events.append,**kw})

    def test_real_child_waits_then_returns_private_output(self):
        out = self.run_child("import sys,time; s=sys.stdin.read(); time.sleep(.22); print(s)")
        self.assertEqual(out.strip(),"input")
        self.assertEqual(self.events[0]["status"],"WAIT_INTENT")
        self.assertEqual(self.events[-1]["status"],"WAIT_END")
        self.assertTrue(any(e["status"]=="WAIT" for e in self.events))
        self.assertTrue(all("input" not in repr(e) for e in self.events))

    def test_input_snapshot_is_encoded_once_at_the_exact_byte_limit(self):
        class CountedPrompt(str):
            encodings = 0

            def encode(self, *args, **kwargs):
                self.encodings += 1
                return super().encode(*args, **kwargs)

        prompt = CountedPrompt("ą" * 524288)
        result = self.run_child(
            "import hashlib,sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())",
            prompt=prompt,
        )
        import hashlib
        self.assertEqual(result.strip(), hashlib.sha256(str(prompt).encode("utf-8")).hexdigest())
        self.assertEqual(prompt.encodings, 1)
        self.assertEqual(self.events[-1]["status"], "WAIT_END")

    def test_input_byte_limit_rejects_one_extra_byte_before_launch(self):
        from unittest.mock import patch
        with patch("autopilot.local_worker.subprocess.Popen") as launch:
            with self.assertRaisesRegex(ValueError, "Invalid bounded executor input"):
                self.run_child("print('synthetic')", prompt="ą" * 524288 + "a")
            launch.assert_not_called()
        self.assertEqual(self.events, [])

    def test_deadline_and_failure_never_claim_wait_end(self):
        with self.assertRaises(TimeoutError):
            self.run_child("import time; time.sleep(5)",timeout_seconds=1)
        self.assertNotIn("WAIT_END",[e["status"] for e in self.events])
        self.assertEqual(self.events[-1]["status"],"ERR")
        self.assertEqual(self.events[-1]["errorCode"],"DEADLINE")
        self.assertTrue(self.events[-1]["recoveryRequired"])
        self.assertEqual(self.events[-1]["remainingSeconds"],0)
        self.assertFalse(self.events[-1]["semanticProgressVerified"])
        with self.assertRaises(RuntimeError):
            self.run_child("import sys; sys.exit(2)")
        self.assertNotIn("WAIT_END",[e["status"] for e in self.events])

    def test_output_bound_and_invalid_options(self):
        with self.assertRaises(ValueError):
            self.run_child("print('x'*1100000)")
        for kw in ({"timeout_seconds":481},{"interval_seconds":0},{"interval_seconds":float("inf")}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.run_child("print('x')",**kw)

    def test_callback_failure_does_not_report_completion(self):
        events=[]
        def observer(row):
            events.append(row["status"])
            if row["status"] == "WAIT":
                raise RuntimeError("observer failure")
        with self.assertRaisesRegex(RuntimeError,"observer failure"):
            self.run_child("import time; time.sleep(5)",on_event=observer)
        self.assertEqual(events[0],"WAIT_INTENT")
        self.assertNotIn("WAIT_END",events)

    def test_output_overflow_is_detected_before_long_heartbeat_or_deadline(self):
        for stream in ("stdout","stderr"):
            with self.subTest(stream=stream),self.assertRaisesRegex(ValueError,"output exceeds"):
                self.run_child("import sys,time; sys."+stream+
                               ".buffer.write(b'x'*1100000); sys."+stream+
                               ".flush(); time.sleep(10)",
                               interval_seconds=60,timeout_seconds=3)
            self.assertNotIn("WAIT_END",[e["status"] for e in self.events])

    def test_both_pipes_drained_without_deadlock_and_exact_bound_accepted(self):
        out=self.run_child("import sys; sys.stderr.buffer.write(b'e'*1048576); "
                           "sys.stdout.buffer.write(b'o'*1048576)")
        self.assertEqual(len(out),1048576)
        self.assertEqual(out,"o"*1048576)
        self.assertEqual(self.events[-1]["status"],"WAIT_END")
        self.assertTrue(all("eeee" not in repr(e) for e in self.events))

    def test_slow_wait_observer_cannot_starve_pipe_draining(self):
        import time
        events=[]
        def observer(row):
            events.append(row["status"])
            if row["status"]=="WAIT":
                time.sleep(.08)
        out=self.run_child("import time; time.sleep(.15); print('ready')",
                           on_event=observer,interval_seconds=.02,timeout_seconds=3)
        self.assertEqual(out.strip(),"ready")
        self.assertIn("WAIT",events)
        self.assertEqual(events[-1],"WAIT_END")


    def test_watchdog_monotonic_thresholds_and_activity(self):
        from autopilot.local_worker import local_watchdog_observation
        for elapsed, phase in ((0,"ACTIVE"),(10,"SLOW"),(20,"WATCH"),
                               (30,"STALL"),(60,"RECOVERY"),(120,"CHECKPOINT"),
                               (180,"DEADLINE")):
            row=local_watchdog_observation(started=0,last_activity=0,now=elapsed,deadline=180)
            self.assertEqual(row["watchdogPhase"],phase)
            self.assertFalse(row["semanticProgressVerified"])
        row=local_watchdog_observation(started=0,last_activity=119,now=120,deadline=180)
        self.assertEqual((row["quietSeconds"],row["watchdogPhase"]),(1,"ACTIVE"))
        with self.assertRaises(ValueError):
            local_watchdog_observation(started=0,last_activity=2,now=1,deadline=180)

    def test_real_child_reports_actual_clock_and_recovery_metadata(self):
        from datetime import datetime
        out=self.run_child("import time; time.sleep(.15); print('ready')")
        self.assertEqual(out.strip(),"ready")
        for event in self.events:
            self.assertIsNotNone(datetime.fromisoformat(event["observedAt"]).tzinfo)
            self.assertFalse(event["semanticProgressVerified"])
            self.assertGreaterEqual(event["quietSeconds"],0)
        self.assertTrue(any(event["status"]=="WAIT" for event in self.events))

    def test_deadline_after_decoding_does_not_emit_wait_end(self):
        import time
        from unittest.mock import patch

        real_monotonic = time.monotonic
        decoded = False

        def clock():
            return real_monotonic() + (4 if decoded else 0)

        class ClockAdvancingOutput(bytearray):
            def decode(self, *args, **kwargs):
                nonlocal decoded
                value = super().decode(*args, **kwargs)
                decoded = True
                return value

        with patch("autopilot.local_worker.time.monotonic", side_effect=clock), \
                patch("autopilot.local_worker.bytearray", ClockAdvancingOutput, create=True):
            with self.assertRaises(TimeoutError):
                self.run_child("print('synthetic output')")

        self.assertTrue(decoded)
        self.assertNotIn("WAIT_END", [row["status"] for row in self.events])
        self.assertEqual(self.events[-1]["errorCode"], "DEADLINE")
        self.assertEqual(self.events[-1]["processState"], "LEADER_REAPED")
        self.assertTrue(self.events[-1]["recoveryRequired"])
        self.assertFalse(self.events[-1]["semanticProgressVerified"])

    def test_slow_completion_report_cannot_admit_result_past_deadline(self):
        import time
        events=[]
        def observer(row):
            events.append(row)
            if row["status"]=="WAIT_END":
                time.sleep(1.05)
        with self.assertRaisesRegex(TimeoutError,"reporting exceeded deadline"):
            self.run_child("print('done')",on_event=observer,timeout_seconds=1)
        self.assertEqual(events[-1]["status"],"ERR")
        self.assertTrue(events[-1]["recoveryRequired"])

    def test_new_limit_accepts_480_seconds_without_waiting(self):
        self.assertEqual(self.run_child("print('ok')",timeout_seconds=480).strip(),"ok")


    def test_expired_admission_reports_no_started_child(self):
        from unittest.mock import patch
        with patch("autopilot.local_worker.time.monotonic",
                   side_effect=[0,0,1.1]), \
                patch("autopilot.local_worker.subprocess.Popen") as launch:
            with self.assertRaisesRegex(TimeoutError,"admission expired"):
                self.run_child("print('not started')",timeout_seconds=1)
            launch.assert_not_called()
        self.assertEqual([e["status"] for e in self.events],["WAIT_INTENT","ERR"])
        error=self.events[-1]
        self.assertEqual((error["errorCode"],error["processState"]),
                         ("ADMISSION_EXPIRED","NOT_STARTED"))
        self.assertFalse(error["recoveryRequired"])
        self.assertFalse(error["semanticProgressVerified"])
        self.assertEqual(error["remainingSeconds"],0)

    def test_launch_error_is_reported_without_payload_or_false_completion(self):
        from unittest.mock import patch
        original=OSError("private executable path")
        with patch("autopilot.local_worker.subprocess.Popen",side_effect=original) as launch:
            with self.assertRaises(OSError) as exc:
                self.run_child("print('not started')")
            self.assertIs(exc.exception,original)
            launch.assert_called_once()
        self.assertEqual([e["status"] for e in self.events],["WAIT_INTENT","ERR"])
        error=self.events[-1]
        self.assertEqual((error["errorCode"],error["processState"]),
                         ("LAUNCH_FAILED","LAUNCH_UNCONFIRMED"))
        self.assertTrue(error["recoveryRequired"])
        self.assertNotIn("private executable path",repr(error))

    def test_launch_error_preserved_if_error_reporting_also_fails(self):
        from unittest.mock import patch
        original=OSError("launch")
        events=[]
        def observer(row):
            events.append(row)
            if row["status"]=="ERR":
                raise RuntimeError("report unavailable")
        with patch("autopilot.local_worker.subprocess.Popen",side_effect=original):
            with self.assertRaises(OSError) as exc:
                self.run_child("print('not started')",on_event=observer)
            self.assertIs(exc.exception,original)
        self.assertEqual([e["status"] for e in events],["WAIT_INTENT","ERR"])

    def test_cleanup_io_error_preserves_first_failure_and_reports_uncertainty(self):
        from unittest.mock import MagicMock, patch
        for location in ("signal", "wait"):
            with self.subTest(location=location):
                process = MagicMock(pid=1234, returncode=None)
                first = RuntimeError("pipe drain failed")
                cleanup = OSError("private cleanup detail")
                if location == "wait":
                    process.wait.side_effect = cleanup
                with patch("autopilot.local_worker.subprocess.Popen", return_value=process), \
                     patch("autopilot.local_worker.os.set_blocking", side_effect=first), \
                     patch("autopilot.local_worker.os.killpg",
                           side_effect=cleanup if location == "signal" else None):
                    with self.assertRaisesRegex(RuntimeError, "termination unconfirmed") as error:
                        self.run_child("print('synthetic')")
                self.assertIs(error.exception.__cause__, first)
                process.wait.assert_called_once_with(timeout=2)
                self.assertEqual([row["status"] for row in self.events], ["WAIT_INTENT", "ERR"])
                row = self.events[-1]
                self.assertEqual(row["processState"], "TERMINATION_UNCONFIRMED")
                self.assertTrue(row["recoveryRequired"])
                self.assertNotIn("private cleanup detail", repr(row))
