"""Deterministic observations around Warsaw clock changes; no wall clock or host calls."""
import unittest
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from autopilot.live_clock import heartbeat_due, time_marker, timestamp
from autopilot.time_budget import start_budget


try:
    ZoneInfo("Europe/Warsaw")
    HAVE_WARSAW = True
except ZoneInfoNotFoundError:
    HAVE_WARSAW = False


@unittest.skipUnless(HAVE_WARSAW, "Warsaw timezone data unavailable")
class WarsawTransitionTests(unittest.TestCase):
    def test_repeated_local_hour_does_not_look_like_clock_regression(self):
        started = "2026-10-25T00:57:00Z"
        last = "2026-10-25T00:59:30Z"
        observed = "2026-10-25T01:00:30Z"
        self.assertEqual(timestamp(last)["localTime"], "2026-10-25T02:59:30+02:00")
        result = heartbeat_due(started_at=started, last_emitted_at=last,
                               last_observed_at=last, observed_at=observed, ascii_only=True)
        self.assertEqual(result["state"], "DUE")
        self.assertEqual(result["gapSeconds"], 60)
        self.assertEqual(result["marker"]["text"], "[AP] [2026-10-25T02:00:30+01:00] [TIME]")
        self.assertEqual(result["marker"]["delivery"], "UNCONFIRMED")

    def test_two_representations_of_one_observation_do_not_emit_twice(self):
        budget = start_budget("2026-10-25T00:58:00Z", minutes=10)
        first = time_marker(budget, "2026-10-25T01:00:30Z")
        same = time_marker(first["budget"], "2026-10-25T02:00:30+01:00",
                           last_marker_at=first["lastMarkerAt"])
        self.assertIsNotNone(first["marker"])
        self.assertEqual(same["state"], "RUNNING")
        self.assertEqual(same["lastMarkerAt"], first["lastMarkerAt"])
        self.assertIsNone(same["marker"])

    def test_skipped_local_hour_does_not_charge_extra_budget(self):
        budget = start_budget("2026-03-29T00:59:00Z", minutes=10)
        result = time_marker(budget, "2026-03-29T01:00:00Z", ascii_only=True)
        self.assertEqual(result["marker"]["localTime"], "2026-03-29T03:00:00+02:00")
        self.assertEqual(result["marker"]["elapsedSeconds"], 60)
        self.assertEqual(result["marker"]["remainingSeconds"], 540)


if __name__ == "__main__":
    unittest.main()
