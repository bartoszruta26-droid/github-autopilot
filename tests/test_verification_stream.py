import io
import unittest
from unittest.mock import patch

from autopilot.runner import emit_ci_wait, emit_executor_wait, emit_verification_start


class VerificationStreamTests(unittest.TestCase):
    def test_closed_local_stderr_does_not_interrupt_verification(self):
        stream = io.StringIO()
        stream.close()
        with patch("sys.stderr", stream):
            emit_verification_start("local_scope")

    def test_telemetry_does_not_hide_unrecognised_verification_phase(self):
        with self.assertRaises(KeyError):
            emit_verification_start("unknown")

    def test_closed_stream_does_not_replace_wait_events_with_exceptions(self):
        stream = io.StringIO()
        stream.close()
        for emit, event in [
            (emit_ci_wait, {"status": "WAITING", "observedAt": "2026-12-07T09:00:00+00:00",
                            "nextCheckAt": "2026-12-07T09:00:15+00:00", "waitingSeconds": 0}),
            (emit_executor_wait, {"status": "WAIT", "observedAt": "2026-12-07T09:00:00+00:00",
                                  "elapsedSeconds": 10}),
        ]:
            with self.subTest(emitter=emit.__name__), patch("sys.stderr", stream):
                emit(event)

    def test_broken_flush_is_not_a_ci_outcome(self):
        class BrokenFlush(io.StringIO):
            def flush(self):
                raise BrokenPipeError("synthetic disconnected stream")

        event = {"status": "WAIT_FINISHED", "observedAt": "2026-12-07T09:00:15+00:00",
                 "nextCheckAt": "2026-12-07T09:00:15+00:00", "waitingSeconds": 15}
        with patch("sys.stderr", BrokenFlush()):
            emit_ci_wait(event)

    def test_available_stream_reports_wait_and_end_without_claiming_success(self):
        stream = io.StringIO()
        event = {"status": "WAITING", "observedAt": "2026-12-07T09:00:00+00:00",
                 "nextCheckAt": "2026-12-07T09:00:15+00:00", "waitingSeconds": 0}
        with patch("sys.stderr", stream):
            emit_ci_wait(event)
            emit_ci_wait(dict(event, status="WAIT_FINISHED"))
        self.assertIn("[WAIT]", stream.getvalue())
        self.assertIn("[WAIT_END]", stream.getvalue())
        self.assertIn("CI result not yet verified", stream.getvalue())

    def test_strict_ascii_keeps_verification_and_wait_timestamps(self):
        raw = io.BytesIO()
        with io.TextIOWrapper(raw, encoding="ascii", errors="strict") as stream:
            event = {"status": "WAIT_FINISHED", "observedAt": "2026-12-07T09:00:15+00:00",
                     "nextCheckAt": "2026-12-07T09:00:15+00:00", "waitingSeconds": 15}
            with patch("sys.stderr", stream), patch("autopilot.runner.stamp", return_value=event["observedAt"]):
                emit_verification_start("local_scope")
                emit_ci_wait(event)
            lines = raw.getvalue().decode("ascii").splitlines()
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[0].startswith("[AP] [2026-12-07T10:00:15+01:00]"))
        self.assertIn("[ACTIVE]", lines[0])
        self.assertIn("VERIFY:", lines[1])
        self.assertIn("[WAIT_END]", lines[2])
        self.assertIn("CI result not yet verified", lines[3])
