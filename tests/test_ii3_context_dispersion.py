"""Reproducible context timing noise statistics use synthetic clocks only."""
import unittest
from autopilot.ii3_context_microbench import benchmark_synthetic_context

HEAD = "a" * 40


def ticks(values):
    return iter(values).__next__


class ContextDispersionTests(unittest.TestCase):
    def test_nearest_rank_p95_and_mad_for_five_samples(self):
        samples = [1, 3, 5, 7, 9]
        item = benchmark_synthetic_context(
            "owner/repo", HEAD, count=0, required_count=0, warmups=0, repeats=5,
            clock=ticks([v for d in samples for v in (0, d)]),
        )
        self.assertEqual(item["p95WallNs"], 9)
        self.assertEqual(item["medianAbsoluteDeviationWallNs"], 2)
        self.assertEqual(item["wallSpreadNs"], 8)
        self.assertEqual(item["wallSamplesNs"], tuple(samples))
        self.assertEqual(item["observation"], "SYNTHETIC")

    def test_single_sample_has_zero_noise(self):
        item = benchmark_synthetic_context(
            "owner/repo", HEAD, count=0, required_count=0, warmups=0, repeats=1,
            clock=ticks([0, 0]),
        )
        self.assertEqual(item["p95WallNs"], 0)
        self.assertEqual(item["medianAbsoluteDeviationWallNs"], 0)
        self.assertEqual(item["wallSpreadNs"], 0)


if __name__ == "__main__":
    unittest.main()
