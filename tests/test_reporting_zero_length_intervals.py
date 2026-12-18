"""A timestamp-only observation can widen the reporting window, not coverage."""
import unittest

from autopilot.run_reporting import summarize_runs
from test_run_reporting import run


class ZeroLengthIntervalsTest(unittest.TestCase):
    def test_two_instantaneous_runs_have_no_coverage_or_rate(self):
        first = run(endedAt="2026-12-03T19:00:00+01:00")
        second = run("two", startedAt="2026-12-03T18:00:09Z",
                     endedAt="2026-12-03T18:00:09Z")
        result = summarize_runs([second, first], authorized=True, observation="SYNTHETIC")
        self.assertEqual(result["observedIntervals"], dict(
            windowSeconds=9, coveredSeconds=0, overlappingSeconds=0,
            observedRuns=2, totalRuns=2))
        self.assertEqual(result["summedRunSeconds"]["total"], 0)
        self.assertIsNone(result["unitsPerRunHour"])
        self.assertIsNone(result["hostSpeedup"])

    def test_instant_at_boundary_does_not_create_overlap(self):
        first = run(endedAt="2026-12-03T18:00:02Z")
        second = run("two", startedAt="2026-12-03T18:00:02Z",
                     endedAt="2026-12-03T18:00:04Z")
        marker = run("marker", startedAt="2026-12-03T19:00:02+01:00",
                     endedAt="2026-12-03T18:00:02Z")
        result = summarize_runs([second, marker, first], authorized=True,
                                observation="SYNTHETIC")
        self.assertEqual(result["observedIntervals"], dict(
            windowSeconds=4, coveredSeconds=4, overlappingSeconds=0,
            observedRuns=3, totalRuns=3))


if __name__ == "__main__":
    unittest.main()
