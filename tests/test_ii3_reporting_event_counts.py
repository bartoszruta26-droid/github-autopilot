"""Invalid synthetic event counters may not claim measured overlap."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import unittest

from autopilot.run_reporting import _observed_intervals

START = datetime(2026, 12, 15, tzinfo=timezone.utc)
END = START + timedelta(seconds=10)


class IntervalEventCountTests(unittest.TestCase):
    def test_more_active_intervals_than_observed_runs_rejected(self):
        with self.assertRaisesRegex(ValueError, "event"):
            _observed_intervals(Counter({START: 2, END: -2}), 1, 1)

    def test_boolean_event_count_rejected(self):
        with self.assertRaisesRegex(ValueError, "event"):
            _observed_intervals(Counter({START: True, END: -1}), 1, 1)

    def test_fractional_event_count_rejected(self):
        with self.assertRaisesRegex(ValueError, "event"):
            _observed_intervals(Counter({START: 0.5, END: -0.5}), 1, 1)

    def test_valid_two_run_overlap_retained(self):
        item = _observed_intervals(Counter({
            START: 2, END: -2,
        }), 2, 2)
        self.assertEqual(item["overlappingSeconds"], 10)
        self.assertEqual(item["coveredSeconds"], 10)


if __name__ == "__main__":
    unittest.main()
