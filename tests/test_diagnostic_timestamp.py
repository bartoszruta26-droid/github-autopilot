"""Timestamp is a delivery field, independent of debug verbosity."""
import unittest
from autopilot.verbose import debug_event, diagnostic_message


class DiagnosticTimestampTests(unittest.TestCase):
    def test_prefix_at_all_levels_and_clock_states(self):
        observations = (
            ("2026-07-01T11:00:00Z", "2026-07-01T13:00:00+02:00"),
            ("2026-12-04T22:21:22Z", "2026-12-04T23:21:22+01:00"),
            (None, "TIME_UNKNOWN"),
        )
        for observed, stamp in observations:
            event = debug_event(sequence=1, stage="READ", status="SUCCESS", code="OBSERVED",
                                attempted=True, attempt=1, observed_at=observed)
            for level in range(5):
                for ascii_only, identity in ((True, "[AP]"), (False, "🤖 [AP]")):
                    with self.subTest(observed=observed, level=level, ascii_only=ascii_only):
                        message = diagnostic_message(event, debug=level, ascii_only=ascii_only)
                        self.assertTrue(message.startswith(f"{identity} [{stamp}] "))
                        self.assertIn(" | SUCCESS | OBSERVED", message)
                        if ascii_only:
                            self.assertTrue(message.isascii())

    def test_delivery_observation_does_not_change_event_evidence(self):
        event = debug_event(sequence=2, stage="READ", status="SUCCESS", code="OBSERVED",
                            attempted=True, attempt=1, observed_at="2026-12-04T22:21:22Z")
        message = diagnostic_message(event, debug=4, ascii_only=True,
                                     emitted_at="2026-12-04T22:23:00Z")
        self.assertTrue(message.startswith("[AP] [2026-12-04T23:23:00+01:00] "))
        self.assertIn("observedAt=2026-12-04T22:21:22+00:00", message)
