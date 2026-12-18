"""Nearest-rank P99 synthetic telemetry, separate CPU and wall clocks."""
import unittest
from autopilot.synthetic_microbench import measure_synthetic

SHA = "a" * 40


class P99SyntheticTests(unittest.TestCase):
    def test_p99_nearest_rank_for_100_samples_independent_clocks(self):
        wall_samples = list(range(100, 0, -1))
        cpu_samples = list(range(100))
        wall_ticks = iter(v for d in wall_samples for v in (0, d))
        cpu_ticks = iter(v for d in cpu_samples for v in (0, d))
        result = measure_synthetic(
            lambda: None, head_sha=SHA, warmups=0, repeats=100,
            wall_clock=lambda: next(wall_ticks),
            cpu_clock=lambda: next(cpu_ticks),
        )
        self.assertEqual(result["p99WallNs"], 99)
        self.assertEqual(result["p99CpuNs"], 98)

    def test_one_sample_p99_equals_sample(self):
        wall_ticks = iter([0, 7])
        cpu_ticks = iter([0, 3])
        result = measure_synthetic(
            lambda: None, head_sha=SHA, warmups=0, repeats=1,
            wall_clock=lambda: next(wall_ticks),
            cpu_clock=lambda: next(cpu_ticks),
        )
        self.assertEqual(result["p99WallNs"], 7)
        self.assertEqual(result["p99CpuNs"], 3)


if __name__ == "__main__":
    unittest.main()
