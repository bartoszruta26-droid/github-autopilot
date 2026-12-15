"""Synthetic timing and semantic stability of context selection (no host timing)."""
import unittest
from unittest.mock import patch
from autopilot.ii3_context_microbench import benchmark_synthetic_context

HEAD = "a" * 40


def ticks(*numbers):
    values = iter(numbers)
    return lambda: next(values)


def measure(**kw):
    return benchmark_synthetic_context("owner/repo", HEAD, **kw)


class ContextMicrobenchmarkTests(unittest.TestCase):
    def test_injected_clock_has_repeatable_median(self):
        item = measure(count=4, required_count=1, warmups=2, repeats=3,
                       clock=ticks(0, 5, 5, 15, 15, 30))
        self.assertEqual(item["wallSamplesNs"], (5, 10, 15))
        self.assertEqual(item["medianWallNs"], 10)
        self.assertEqual((item["minWallNs"], item["maxWallNs"]), (5, 15))

    def test_fixture_provenance_never_claims_host_results(self):
        item = measure(count=1, required_count=0, warmups=0, repeats=1,
                       clock=ticks(0, 1))
        self.assertEqual(item["observation"], "SYNTHETIC")
        self.assertFalse(item["verifiedGitBlobs"])
        self.assertIsNone(item["hostSpeedup"])
        self.assertIsNone(item["quotaSavings"])
        self.assertEqual(item["sourceHead"], HEAD)

    def test_empty_fixture_is_a_valid_zero_selection(self):
        item = measure(count=0, required_count=0, budget_bytes=0,
                       warmups=0, repeats=1, clock=ticks(0, 1))
        self.assertTrue(item["ready"])
        self.assertEqual(item["selectedCount"], 0)
        self.assertEqual(item["usedBytes"], 0)

    def test_required_budget_shortfall_is_not_success(self):
        item = measure(count=2, required_count=2, budget_bytes=0,
                       warmups=0, repeats=1, clock=ticks(0, 1))
        self.assertFalse(item["ready"])
        self.assertEqual(item["selectedCount"], 0)

    def test_clock_regression_fails_closed(self):
        with self.assertRaises(ValueError):
            measure(count=1, required_count=0, warmups=0, repeats=1,
                    clock=ticks(11, 10))

    def test_invalid_clock_type_fails_closed(self):
        for v in (True, 1.5, -1):
            with self.subTest(v=v), self.assertRaises(ValueError):
                measure(count=1, required_count=0, warmups=0, repeats=1,
                        clock=ticks(v, 5))

    def test_bounded_repetitions_and_warmups(self):
        for overrides in ({"repeats": 0}, {"repeats": 65},
                          {"repeats": True}, {"warmups": -1},
                          {"warmups": 17}, {"warmups": True}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                measure(**overrides)

    def test_invalid_budget_values(self):
        for budget in (-1, True, 1.5, 1_000_000_001):
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                measure(budget_bytes=budget)

    def test_semantics_must_match_between_repeated_selections(self):
        base = {"ready": True, "selected": [], "omitted": [], "usedBytes": 0}
        changed = dict(base, ready=False)
        with patch("autopilot.ii3_context_microbench.select_context",
                   side_effect=[base, changed]), self.assertRaisesRegex(
                       ValueError, "changed between identical"):
            measure(count=0, required_count=0, warmups=0, repeats=2,
                    clock=ticks(0, 1, 1, 2))

    def test_invalid_source_commit_rejected(self):
        with self.assertRaises(ValueError):
            benchmark_synthetic_context("owner/repo", "HEAD")


if __name__ == "__main__":
    unittest.main()
