"""Explicit local zones need not have whole-hour offsets."""
import unittest
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from autopilot.live_clock import timestamp, time_marker
from autopilot.time_budget import start_budget


class ExplicitOffsetTests(unittest.TestCase):
    def test_fractional_zone_preserves_observed_time_budget_and_display(self):
        try:
            ZoneInfo("Asia/Kathmandu")
        except ZoneInfoNotFoundError:
            self.skipTest("requires installed IANA zone data")
        budget = start_budget("2026-12-15T23:58:30Z", minutes=4)
        stamp = "2026-12-15T20:59:30-03:00"
        expected = {"observedAt": "2026-12-15T23:59:30+00:00",
                    "localTime": "2026-12-16T05:44:30+05:45"}
        self.assertEqual(timestamp(stamp, zone="Asia/Kathmandu"), expected)
        row = time_marker(budget, stamp, zone="Asia/Kathmandu", ascii_only=True)
        self.assertEqual(row["lastMarkerAt"], expected["observedAt"])
        self.assertEqual(row["marker"]["localTime"], expected["localTime"])
        self.assertEqual(row["marker"]["text"], "[AP] [2026-12-16T05:44:30+05:45] [TIME]")
        self.assertEqual((row["marker"]["elapsedSeconds"], row["marker"]["remainingSeconds"]), (60, 180))
        self.assertEqual(row["budget"]["deadlineAt"], budget["deadlineAt"])
