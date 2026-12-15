"""Boundary coverage for observed, not scheduled, report timestamps."""
import unittest

from autopilot.live_clock import heartbeat_due


class HeartbeatPrecisionTests(unittest.TestCase):
    def test_one_microsecond_before_and_at_exact_deadline(self):
        history = dict(started_at="2026-01-10T10:00:00Z",
                       last_emitted_at="2026-01-10T11:00:00.123456+01:00",
                       last_observed_at="2026-01-10T10:00:00.123456Z",
                       interval_seconds=60, ascii_only=True)
        early = heartbeat_due(**history, observed_at="2026-01-10T10:01:00.123455Z")
        self.assertEqual(early["state"], "NOT_DUE")
        self.assertIsNone(early["marker"])
        self.assertAlmostEqual(early["gapSeconds"], 59.999999, places=8)
        on_time = heartbeat_due(**history, observed_at="2026-01-10T12:01:00.123456+02:00")
        self.assertEqual(on_time["state"], "DUE")
        self.assertEqual(on_time["lastObservedAt"], "2026-01-10T10:01:00.123456+00:00")
        self.assertEqual(on_time["marker"]["delivery"], "UNCONFIRMED")
        self.assertEqual(on_time["marker"]["text"], "[AP] [2026-01-10T11:01:00.123456+01:00] [TIME]")
