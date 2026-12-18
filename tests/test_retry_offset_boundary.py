"""Retry gates compare instants, not duplicated local clock labels."""
import unittest

from autopilot.time_budget import make_retry_after, observe_retry_after


class RetryOffsetBoundaryTests(unittest.TestCase):
    def test_autumn_clock_fallback_keeps_the_wait_until_exact_utc_instant(self):
        hold = make_retry_after("2026-10-25T02:55:00+02:00", 600, "synthetic-hold")
        before = dict(hold)
        self.assertEqual(hold["notBefore"], "2026-10-25T01:05:00+00:00")
        for timestamp, expected in (
            (None, "OBSERVE_CLOCK"),
            ("2026-10-25T02:54:59+02:00", "CLOCK_REGRESSED"),
            ("2026-10-25T02:00:00+01:00", "WAIT_RETRY_AFTER"),
            ("2026-10-25T02:04:59.999999+01:00", "WAIT_RETRY_AFTER"),
            ("2026-10-25T02:05:00+01:00", None),
            ("2026-10-25T01:05:00Z", None),
        ):
            with self.subTest(timestamp=timestamp):
                self.assertEqual(observe_retry_after(hold, timestamp), expected)
        self.assertEqual(hold, before)
