"""An observed interval is not the difference between displayed wall times."""
import unittest

from autopilot.live_clock import time_marker
from autopilot.time_budget import start_budget


class HalfHourClockTransitionTests(unittest.TestCase):
    def test_repeated_local_minute_after_half_hour_transition_is_not_stale(self):
        opts = {"zone":"Australia/Lord_Howe","ascii_only":True}
        initial = start_budget("2026-04-04T14:44:00Z",minutes=45)
        before = time_marker(initial,"2026-04-04T14:45:00Z",**opts)
        self.assertEqual(before["marker"]["localTime"],"2026-04-05T01:45:00+11:00")
        self.assertEqual(before["marker"]["elapsedSeconds"],60)

        after = time_marker(before["budget"],"2026-04-04T15:15:00Z",
                            last_marker_at=before["lastMarkerAt"],**opts)
        self.assertEqual(after["state"],"RUNNING")
        self.assertEqual(after["marker"]["localTime"],"2026-04-05T01:45:00+10:30")
        self.assertEqual(after["marker"]["elapsedSeconds"],1860)
        self.assertEqual(after["marker"]["remainingSeconds"],840)
        self.assertEqual(after["lastMarkerAt"],"2026-04-04T15:15:00+00:00")
        self.assertEqual(after["budget"]["deadlineAt"],"2026-04-04T15:29:00+00:00")

        duplicate = time_marker(after["budget"],"2026-04-05T01:45:00+10:30",
                                last_marker_at=after["lastMarkerAt"],**opts)
        self.assertIsNone(duplicate["marker"])
        self.assertEqual(duplicate["lastMarkerAt"],after["lastMarkerAt"])
