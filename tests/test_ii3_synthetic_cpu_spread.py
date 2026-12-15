"""CPU extrema and spread remain independent from wall-clock synthetic timing."""
import unittest
from autopilot.synthetic_microbench import measure_synthetic

SHA = "a" * 40


def ticks(values):
    return iter(values).__next__


class CpuSpreadTests(unittest.TestCase):
    def measure(self, walls, cpus):
        self.assertEqual(len(walls), len(cpus))
        return measure_synthetic(
            lambda: None, head_sha=SHA, warmups=0, repeats=len(walls),
            wall_clock=ticks([v for d in walls for v in (0, d)]),
            cpu_clock=ticks([v for d in cpus for v in (0, d)]),
        )

    def test_cpu_min_max_and_spread_are_distinct_from_wall(self):
        item = self.measure([10, 80, 20], [1, 4, 9])
        self.assertEqual((item["minCpuNs"], item["maxCpuNs"], item["cpuSpreadNs"]), (1, 9, 8))
        self.assertEqual(item["wallSpreadNs"], 70)
        self.assertEqual(item["minWallNs"], 10)
        self.assertEqual(item["maxWallNs"], 80)

    def test_single_sample_has_zero_spread(self):
        item = self.measure([33], [2])
        self.assertEqual(item["cpuSpreadNs"], 0)
        self.assertEqual(item["wallSpreadNs"], 0)

    def test_zero_samples_not_allowed(self):
        with self.assertRaises(ValueError):
            measure_synthetic(lambda: None, head_sha=SHA, warmups=0, repeats=0)


if __name__ == "__main__":
    unittest.main()
