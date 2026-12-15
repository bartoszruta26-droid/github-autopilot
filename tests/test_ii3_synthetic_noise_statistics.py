"""Deterministic dispersion tests for local synthetic measurements only."""
import unittest

from autopilot.synthetic_microbench import measure_synthetic

SHA = "a" * 40


def ticks(values):
    return iter(values).__next__


class SyntheticNoiseStatisticsTests(unittest.TestCase):
    def measure(self, walls, cpus):
        wall_ticks = [v for duration in walls for v in (0, duration)]
        cpu_ticks = [v for duration in cpus for v in (0, duration)]
        return measure_synthetic(
            lambda: None, head_sha=SHA, warmups=0, repeats=len(walls),
            wall_clock=ticks(wall_ticks), cpu_clock=ticks(cpu_ticks),
        )

    def test_p95_and_median_absolute_deviation_are_separate_for_wall_and_cpu(self):
        item = self.measure([4, 8, 12, 16, 20], [1, 2, 3, 4, 5])
        self.assertEqual(item["p95WallNs"], 20)
        self.assertEqual(item["p95CpuNs"], 5)
        self.assertEqual(item["medianAbsoluteDeviationWallNs"], 4)
        self.assertEqual(item["medianAbsoluteDeviationCpuNs"], 1)

    def test_nearest_rank_p95_for_twenty_samples_is_nineteenth(self):
        item = self.measure(list(range(20, 0, -1)), list(range(20)))
        self.assertEqual(item["p95WallNs"], 19)
        self.assertEqual(item["p95CpuNs"], 18)

    def test_single_zero_sample_has_zero_dispersion_and_percentile(self):
        item = self.measure([0], [0])
        self.assertEqual(item["p95WallNs"], 0)
        self.assertEqual(item["medianAbsoluteDeviationWallNs"], 0)
        self.assertEqual(item["p95CpuNs"], 0)
        self.assertEqual(item["medianAbsoluteDeviationCpuNs"], 0)
        self.assertIsNone(item["hostSpeedup"])


if __name__ == "__main__":
    unittest.main()
