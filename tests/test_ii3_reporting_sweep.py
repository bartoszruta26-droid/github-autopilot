"""II-3 deterministic event-sweep tests (synthetic intervals, never host proof)."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import unittest
from autopilot.run_reporting import _observed_intervals

START = datetime(2026, 12, 15, tzinfo=timezone.utc)


def summary(intervals, observed=None, total=None):
    events = Counter()
    for a, b in intervals:
        events[START + timedelta(seconds=a)] += 1
        events[START + timedelta(seconds=b)] -= 1
    n = len(intervals)
    return _observed_intervals(events, n if observed is None else observed,
                               n if total is None else total)


class IntervalSweepRegressions(unittest.TestCase):
    def test_single_interval(self):
        result = summary([(0, 30)])
        self.assertEqual((result["windowSeconds"], result["coveredSeconds"],
                          result["overlappingSeconds"]), (30, 30, 0))

    def test_nested_interval(self):
        result = summary([(0, 30), (10, 20)])
        self.assertEqual((result["windowSeconds"], result["coveredSeconds"],
                          result["overlappingSeconds"]), (30, 30, 10))

    def test_adjacent_intervals_are_not_overlap(self):
        result = summary([(0, 10), (10, 20)])
        self.assertEqual((result["coveredSeconds"], result["overlappingSeconds"]), (20, 0))

    def test_gap_is_in_window_not_coverage(self):
        result = summary([(0, 10), (20, 30)])
        self.assertEqual((result["windowSeconds"], result["coveredSeconds"]), (30, 20))

    def test_triple_nested_overlap_counts_once(self):
        result = summary([(0, 50), (10, 40), (20, 30)])
        self.assertEqual((result["coveredSeconds"], result["overlappingSeconds"]), (50, 30))

    def test_same_start_is_supported(self):
        result = summary([(0, 10), (0, 20)])
        self.assertEqual((result["coveredSeconds"], result["overlappingSeconds"]), (20, 10))

    def test_same_end_is_supported(self):
        result = summary([(0, 20), (10, 20)])
        self.assertEqual((result["coveredSeconds"], result["overlappingSeconds"]), (20, 10))

    def test_zero_duration_does_not_create_coverage(self):
        result = summary([(0, 0), (2, 4)])
        self.assertEqual((result["windowSeconds"], result["coveredSeconds"],
                          result["overlappingSeconds"]), (4, 2, 0))

    def test_partial_observation_remains_unknown(self):
        result = summary([(0, 10)], observed=1, total=2)
        self.assertIsNone(result["windowSeconds"])
        self.assertIsNone(result["coveredSeconds"])
        self.assertIsNone(result["overlappingSeconds"])

    def test_input_order_is_irrelevant(self):
        data = [(0, 50), (10, 30), (20, 40), (60, 75)]
        self.assertEqual(summary(data), summary(data[::-1]))

    def test_many_adjacent_intervals_have_zero_overlap(self):
        intervals = [(i, i+1) for i in range(200)]
        result = summary(intervals)
        self.assertEqual((result["coveredSeconds"], result["overlappingSeconds"]), (200, 0))


if __name__ == "__main__":
    unittest.main()
