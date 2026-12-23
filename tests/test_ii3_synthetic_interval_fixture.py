"""Boundary and repeatability checks for synthetic interval event fixtures."""
import unittest
from autopilot.run_reporting import _observed_intervals
from autopilot.synthetic_interval_fixture import synthetic_interval_fixture


def report(**kwargs):
    fixture = synthetic_interval_fixture(**kwargs)
    return _observed_intervals(fixture["events"], fixture["observedRuns"],
                               fixture["totalRuns"])


class SyntheticIntervalFixtureTests(unittest.TestCase):
    def test_identical_input_is_repeatable(self):
        self.assertEqual(synthetic_interval_fixture(count=30, stride_seconds=6),
                         synthetic_interval_fixture(count=30, stride_seconds=6))

    def test_synthetic_provenance_never_claims_host_parallelism(self):
        item = synthetic_interval_fixture()
        self.assertEqual(item["observation"], "SYNTHETIC")
        self.assertIs(item["hostConcurrencyProven"], False)
        self.assertIsNone(item["hostSpeedup"])
        self.assertIsNone(item["quotaSavings"])

    def test_adjacent_intervals_have_no_overlap(self):
        result = report(count=3, duration_seconds=10, stride_seconds=10)
        self.assertEqual((result["windowSeconds"], result["coveredSeconds"],
                          result["overlappingSeconds"]), (30, 30, 0))

    def test_overlap_counts_union_once(self):
        result = report(count=3, duration_seconds=10, stride_seconds=5)
        self.assertEqual((result["windowSeconds"], result["coveredSeconds"],
                          result["overlappingSeconds"]), (20, 20, 10))

    def test_gaps_contribute_to_window_not_coverage(self):
        result = report(count=3, duration_seconds=5, stride_seconds=10)
        self.assertEqual((result["windowSeconds"], result["coveredSeconds"],
                          result["overlappingSeconds"]), (25, 15, 0))

    def test_zero_duration_stays_zero(self):
        result = report(count=3, duration_seconds=0, stride_seconds=10)
        self.assertEqual((result["windowSeconds"], result["coveredSeconds"],
                          result["overlappingSeconds"]), (20, 0, 0))

    def test_three_simultaneous_intervals_do_not_triple_count(self):
        result = report(count=3, duration_seconds=5, stride_seconds=0)
        self.assertEqual((result["windowSeconds"], result["coveredSeconds"],
                          result["overlappingSeconds"]), (5, 5, 5))

    def test_empty_fixture_does_not_invent_zero_measurement(self):
        result = report(count=0)
        self.assertIsNone(result["windowSeconds"])
        self.assertIsNone(result["coveredSeconds"])

    def test_each_interval_has_balanced_start_and_end(self):
        item = synthetic_interval_fixture(count=203, duration_seconds=17,
                                          stride_seconds=11)
        self.assertEqual(sum(item["events"].values()), 0)
        self.assertEqual(item["observedRuns"], 203)

    def test_reject_unsafe_count_and_clock_types(self):
        for opts in ({"count": -1}, {"count": 4097}, {"count": True},
                     {"duration_seconds": -1}, {"duration_seconds": 3601},
                     {"duration_seconds": 1.5}, {"stride_seconds": -1},
                     {"stride_seconds": 3601}, {"stride_seconds": True}):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                synthetic_interval_fixture(**opts)


if __name__ == "__main__":
    unittest.main()
