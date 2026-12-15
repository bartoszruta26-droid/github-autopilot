"""A synthetic warmup must not hide unstable deterministic context selection."""
import unittest
from unittest.mock import patch

from autopilot.ii3_context_microbench import benchmark_synthetic_context

HEAD = "a" * 40


def ticks(*numbers):
    return iter(numbers).__next__


class ContextWarmupStabilityTests(unittest.TestCase):
    def test_changed_warmup_selection_is_not_hidden_by_stable_samples(self):
        stable = {"ready": True, "selected": ["a"], "omitted": [], "usedBytes": 1}
        changed = dict(stable, ready=False)
        with patch("autopilot.ii3_context_microbench.select_context",
                   side_effect=[changed, stable, stable, stable]):
            with self.assertRaisesRegex(ValueError, "changed between identical"):
                benchmark_synthetic_context(
                    "owner/repo", HEAD, count=0, required_count=0,
                    warmups=2, repeats=2, clock=ticks(0, 1, 1, 2))

    def test_equal_but_distinct_warmup_and_sample_results_are_valid(self):
        stable = {"ready": True, "selected": [], "omitted": [], "usedBytes": 0}
        with patch("autopilot.ii3_context_microbench.select_context",
                   side_effect=[dict(stable), dict(stable), dict(stable)]):
            result = benchmark_synthetic_context(
                "owner/repo", HEAD, count=0, required_count=0,
                warmups=1, repeats=2, clock=ticks(0, 3, 3, 7))
        self.assertEqual(result["wallSamplesNs"], (3, 4))
        self.assertEqual(result["selectedCount"], 0)


if __name__ == "__main__":
    unittest.main()
