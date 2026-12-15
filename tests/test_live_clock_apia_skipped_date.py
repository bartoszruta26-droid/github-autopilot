"""A local calendar date can disappear without a gap in elapsed UTC."""
import unittest
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from autopilot.live_clock import time_marker
from autopilot.time_budget import start_budget


class ApiaClockTests(unittest.TestCase):
    def test_calendar_skip_neither_invents_a_marker_nor_consumes_budget(self):
        try:
            ZoneInfo("Pacific/Apia")
        except ZoneInfoNotFoundError:
            self.skipTest("Pacific/Apia timezone data is unavailable")
        budget = start_budget("2011-12-30T09:58:00+00:00", minutes=10)
        before = time_marker(budget, "2011-12-30T09:59:00+00:00",
                             zone="Pacific/Apia", ascii_only=True)
        self.assertEqual(before["marker"]["localTime"], "2011-12-29T23:59:00-10:00")
        self.assertEqual(before["marker"]["elapsedSeconds"], 60)
        after = time_marker(before["budget"], "2011-12-30T10:00:00+00:00",
                            zone="Pacific/Apia", ascii_only=True,
                            last_marker_at=before["lastMarkerAt"])
        self.assertEqual(after["marker"]["localTime"], "2011-12-31T00:00:00+14:00")
        self.assertEqual(after["marker"]["observedAt"], "2011-12-30T10:00:00+00:00")
        self.assertEqual(after["marker"]["elapsedSeconds"], 120)
        self.assertEqual(after["marker"]["remainingSeconds"], 480)
        self.assertEqual(after["marker"]["text"], "[AP] [2011-12-31T00:00:00+14:00] [TIME]")
        repeated = time_marker(after["budget"], "2011-12-31T00:00:00+14:00",
                               zone="Pacific/Apia", ascii_only=True,
                               last_marker_at=after["lastMarkerAt"])
        self.assertIsNone(repeated["marker"])
        self.assertEqual(repeated["lastMarkerAt"], after["lastMarkerAt"])
