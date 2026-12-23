"""Reject malformed synthetic event sweeps instead of reporting misleading coverage."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import unittest

from autopilot.run_reporting import _observed_intervals

START = datetime(2026, 12, 15, tzinfo=timezone.utc)
END = START + timedelta(seconds=10)


class CorruptEventSweepTests(unittest.TestCase):
    def test_empty_event_map_cannot_claim_one_observed_interval(self):
        with self.assertRaisesRegex(ValueError, "event"):
            _observed_intervals(Counter(), 1, 1)

    def test_negative_active_interval_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "event"):
            _observed_intervals(Counter({START: -1, END: 1}), 1, 1)

    def test_unbalanced_interval_events_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "event"):
            _observed_intervals(Counter({START: 1, END: 0}), 1, 1)

    def test_balanced_zero_length_interval_remains_supported(self):
        result = _observed_intervals(Counter({START: 0}), 1, 1)
        self.assertEqual(result["windowSeconds"], 0)
        self.assertEqual(result["coveredSeconds"], 0)
        self.assertEqual(result["overlappingSeconds"], 0)


if __name__ == "__main__":
    unittest.main()
