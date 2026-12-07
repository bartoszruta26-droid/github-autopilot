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

    def test_write_only_host_adapter_does_not_need_a_tty_probe(self):
        class Sink:
            def __init__(self):
                self.parts = []
                self.flushes = 0

            def write(self, text):
                self.parts.append(text)
                return len(text)

            def flush(self):
                self.flushes += 1

        class UnavailableProbe(Sink):
            def isatty(self):
                raise OSError("no terminal device")

        instant = "2026-12-07T09:00:15+00:00"
        for stream in (Sink(), UnavailableProbe()):
            with self.subTest(stream=type(stream).__name__), patch("sys.stderr", stream):
                emit_executor_wait({"status": "WAIT_END", "observedAt": instant, "elapsedSeconds": 15})
            lines = "".join(stream.parts).splitlines()
            self.assertEqual(len(lines), 2)
            self.assertIn("[2026-12-07T10:00:15+01:00]", lines[0])
            self.assertIn("[WAIT_END]", lines[0])
            self.assertIn("worktree effect not yet verified", lines[1])
            self.assertNotIn(chr(27), "".join(lines))
            self.assertEqual(stream.flushes, 1)

    def test_unavailable_encoding_metadata_preserves_wait_end_once(self):
        class AsciiSink(io.StringIO):
            def write(self, text):
                text.encode("ascii", "strict")
                return super().write(text)

        class BrokenEncodingProbe(AsciiSink):
            @property
            def encoding(self):
                raise OSError("encoding metadata unavailable")

        class UnknownEncodingProbe(AsciiSink):
            encoding = "nonexistent-adapter-encoding"

        instant = "2026-12-07T09:00:15+00:00"
        for stream in (BrokenEncodingProbe(), UnknownEncodingProbe()):
            with self.subTest(stream=type(stream).__name__), patch("sys.stderr", stream):
                emit_ci_wait({"status": "WAIT_FINISHED", "observedAt": instant,
                              "nextCheckAt": instant, "waitingSeconds": 15})
            lines = stream.getvalue().splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(lines[0].count("[WAIT_END]"), 1)
            self.assertIn("[2026-12-07T10:00:15+01:00]", lines[0])
            self.assertIn("CI result not yet verified", lines[1])

    def test_optional_encoding_property_can_be_unimplemented(self):
        class AsciiOnlyAdapter:
            def __init__(self):
                self.parts = []

            @property
            def encoding(self):
                raise NotImplementedError("codec metadata not supported")

            def write(self, text):
                text.encode("ascii", "strict")
                self.parts.append(text)

        stream = AsciiOnlyAdapter()
        instant = "2026-12-07T09:00:15+00:00"
        with patch("sys.stderr", stream):
            emit_ci_wait({"status": "WAIT_FINISHED", "observedAt": instant,
                          "nextCheckAt": instant, "waitingSeconds": 15})
        self.assertEqual(len(stream.parts), 1)
        header, detail = stream.parts[0].splitlines()
        self.assertIn("[2026-12-07T10:00:15+01:00]", header)
        self.assertIn("[WAIT_END]", header)
        self.assertIn("CI result not yet verified", detail)

    def test_write_only_host_receives_one_complete_diagnostic(self):
        class WriteOnly:
            encoding = "utf-8"

            def __init__(self):
                self.parts = []

            def write(self, text):
                self.parts.append(text)
                return len(text)

        stream = WriteOnly()
        instant = "2026-12-07T09:00:15+00:00"
        with patch("sys.stderr", stream):
            emit_executor_wait({"status": "WAIT_END", "observedAt": instant, "elapsedSeconds": 15})
        self.assertEqual(len(stream.parts), 1)
        self.assertTrue(stream.parts[0].endswith("\n"))
        header, detail = stream.parts[0].splitlines()
        self.assertIn("[2026-12-07T10:00:15+01:00]", header)
        self.assertIn("[WAIT_END]", header)
        self.assertIn("worktree effect not yet verified", detail)

    def test_sink_without_codec_metadata_gets_one_ascii_marker(self):
        class AsciiSinkWithoutEncoding:
            def __init__(self):
                self.parts = []

            def write(self, text):
                text.encode("ascii", "strict")
                self.parts.append(text)
                return len(text)

        instant = "2026-12-07T09:00:15+00:00"
        stream = AsciiSinkWithoutEncoding()
        with patch("sys.stderr", stream):
            emit_ci_wait({"status": "WAIT_FINISHED", "observedAt": instant,
                          "nextCheckAt": instant, "waitingSeconds": 15})
        self.assertEqual(len(stream.parts), 1)
        header, detail = stream.parts[0].splitlines()
        self.assertTrue(header.startswith("[AP] [2026-12-07T10:00:15+01:00]"))
        self.assertIn("[WAIT_END]", header)
        self.assertIn("CI result not yet verified", detail)

    def test_explicit_ascii_telemetry_renders_detail_as_ascii(self):
        from autopilot.verbose import two_line_message

        instant = "2026-12-07T09:00:15+00:00"
        out = two_line_message("WAIT_END", "Koniec próby: ścieżka Łódź.",
                               observed_at=instant, ascii_only=True)
        self.assertTrue(out.isascii())
        head, detail = out.splitlines()
        self.assertIn("[2026-12-07T10:00:15+01:00]", head)
        self.assertIn("[WAIT_END]", head)
        self.assertIn(r"pr\xf3by", detail)

    def test_verification_start_marks_unavailable_diagnostic_clock(self):
        stream = io.StringIO()
        with patch("sys.stderr", stream), patch("autopilot.runner.stamp",
                                                side_effect=OSError("clock unavailable")):
            emit_verification_start("local_scope")
        head, detail = stream.getvalue().splitlines()
        self.assertIn("[TIME_UNKNOWN]", head)
        self.assertIn("[ACTIVE]", head)
        self.assertIn("VERIFY:", detail)


    def test_optional_tty_and_flush_hooks_can_be_unimplemented(self):
        class PartialAdapter(io.StringIO):
            def isatty(self):
                raise NotImplementedError("not a terminal")

            def flush(self):
                raise NotImplementedError("no flush support")

        stream = PartialAdapter()
        instant = "2026-12-07T09:00:15+00:00"
        with patch("sys.stderr", stream):
            emit_executor_wait({"status": "WAIT_END", "observedAt": instant,
                                "elapsedSeconds": 15})
        head, detail = stream.getvalue().splitlines()
        self.assertIn("[2026-12-07T10:00:15+01:00]", head)
        self.assertIn("[WAIT_END]", head)
        self.assertNotIn(chr(27), head)
        self.assertIn("worktree effect not yet verified", detail)


    def test_adapter_without_writable_channel_does_not_interrupt_verification(self):
        class ReadOnly:
            encoding = "utf-8"

        class UnsupportedWriter(ReadOnly):
            def __init__(self):
                self.attempts = 0

            def write(self, text):
                self.attempts += 1
                raise NotImplementedError("output unavailable")

        unsupported = UnsupportedWriter()
        instant = "2026-12-07T09:00:15+00:00"
        for stream in (ReadOnly(), unsupported):
            with self.subTest(stream=type(stream).__name__), patch("sys.stderr", stream):
                emit_executor_wait({"status": "WAIT_END", "observedAt": instant,
                                    "elapsedSeconds": 15})
        self.assertEqual(unsupported.attempts, 1)


    def test_adapter_with_unavailable_write_property_keeps_ci_result_separate(self):
        class ReadOnly:
            encoding = "utf-8"

            def __init__(self):
                self.lookups = 0

            @property
            def write(self):
                self.lookups += 1
                raise NotImplementedError("output method cannot be bound")

            def flush(self):
                raise AssertionError("there was no write to flush")

        stream = ReadOnly()
        instant = "2026-12-07T09:00:15+00:00"
        with patch("sys.stderr", stream):
            emit_ci_wait({"status": "WAIT_FINISHED", "observedAt": instant,
                          "nextCheckAt": instant, "waitingSeconds": 15})
        self.assertEqual(stream.lookups, 1)


    def test_wait_with_missing_observation_does_not_use_next_check_as_actual_time(self):
        stream = io.StringIO()
        scheduled = "2026-12-07T09:00:15+00:00"
        with patch("sys.stderr", stream):
            emit_ci_wait({"status": "WAIT_FINISHED", "nextCheckAt": scheduled,
                          "waitingSeconds": 15})
        header, detail = stream.getvalue().splitlines()
        self.assertIn("[TIME_UNKNOWN]", header)
        self.assertNotIn("2026-12-07", header)
        self.assertIn("[WAIT_END]", header)
        self.assertIn("nextCheckAt=" + scheduled, detail)
        self.assertIn("CI result not yet verified", detail)

    def test_wait_with_no_next_check_preserves_actual_observation(self):
        instant = "2026-12-07T09:00:15+00:00"
        for extra in ({}, {"nextCheckAt": None}):
            with self.subTest(extra=extra), io.StringIO() as sink:
                with patch("sys.stderr", sink):
                    emit_ci_wait({"status": "WAIT_FINISHED", "observedAt": instant,
                                  "waitingSeconds": 15, **extra})
                header, detail = sink.getvalue().splitlines()
                self.assertIn("2026-12-07T10:00:15+01:00", header)
                self.assertIn("[WAIT_END]", header)
                self.assertNotIn("nextCheckAt=", detail)
                self.assertIn("CI result not yet verified", detail)
