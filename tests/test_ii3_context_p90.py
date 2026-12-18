"""Nearest-rank P90 for bounded synthetic context-selection samples."""
import unittest
from autopilot.ii3_context_microbench import benchmark_synthetic_context

HEAD = "a" * 40


def ticks(values):
    return iter(values).__next__


class ContextTailLatencyTests(unittest.TestCase):
    def test_p90_nearest_rank_for_ten_samples(self):
        samples = list(range(10, 0, -1))
        metrics = benchmark_synthetic_context(
            "owner/repo", HEAD, count=0, required_count=0, warmups=0,
            repeats=len(samples), clock=ticks([v for d in samples for v in (0, d)]))
        self.assertEqual(metrics["p90WallNs"], 9)

    def test_single_zero_sample_is_supported(self):
        metrics = benchmark_synthetic_context(
            "owner/repo", HEAD, count=0, required_count=0, warmups=0,
            repeats=1, clock=ticks([0, 0]))
        self.assertEqual(metrics["p90WallNs"], 0)


if __name__ == "__main__":
    unittest.main()
