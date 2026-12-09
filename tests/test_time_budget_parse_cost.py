"""Measure parsing work without assuming host timing or using real jobs."""
import unittest
from unittest.mock import patch

from autopilot import time_budget as clock


class BudgetParseCostTests(unittest.TestCase):
    def setUp(self):
        self.budget = clock.start_budget("2026-12-08T22:00:00Z", minutes=1)

    def test_one_validation_pass_for_each_saved_instant_per_observation(self):
        for observed, state, parsed in (
            (None, "OBSERVE_CLOCK", 3),
            ("2026-12-08T21:59:59Z", "CLOCK_REGRESSED", 4),
            ("2026-12-08T22:00:10Z", "RUNNING", 4),
            ("2026-12-08T22:00:55Z", "DRAIN", 4),
            ("2026-12-08T22:01:00Z", "TIME_END", 4),
        ):
            with self.subTest(state=state), patch.object(clock, "_instant", wraps=clock._instant) as read:
                result = clock.observe_budget(self.budget, observed, reserve_seconds=10)
                self.assertEqual(result["state"], state)
                self.assertEqual(read.call_count, parsed)
                self.assertEqual(result["budget"]["deadlineAt"], self.budget["deadlineAt"])

    def test_saved_budget_and_reserve_still_validated_when_clock_is_missing(self):
        malformed = {**self.budget, "deadlineAt": self.budget["startedAt"]}
        for budget, reserve, error in (
            (malformed, 0, "Invalid budget interval"),
            (self.budget, True, "Invalid reserve"),
        ):
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                clock.observe_budget(budget, None, reserve_seconds=reserve)

    def test_resume_parses_saved_budget_once_and_preserves_receipt_gate(self):
        for observed, receipt, state, parsed in (
            (None, None, "OBSERVE_CLOCK", 3),
            ("2026-12-08T22:00:10Z", None, "RUNNING", 4),
            ("2026-12-08T23:00:59+01:00", "2026-12-08T23:00:00+01:00", "RUNNING", 5),
            ("2026-12-08T22:01:00Z", "2026-12-08T22:00:00Z", "TIME_END", 5),
        ):
            with self.subTest(state=state, receipt=receipt), patch.object(clock, "_instant", wraps=clock._instant) as read:
                result = clock.command_budget(observed, saved_budget=self.budget, command_started_at=receipt)
                self.assertEqual(result["state"], state)
                self.assertEqual(result["startSource"], "SAVED")
                self.assertEqual(result["budget"]["deadlineAt"], self.budget["deadlineAt"])
                self.assertEqual(read.call_count, parsed)
        with self.assertRaisesRegex(ValueError, "identity disagrees"):
            clock.command_budget(None, saved_budget=self.budget, command_started_at="2026-12-08T21:59:59Z")

    def test_resume_validates_saved_budget_before_competing_override(self):
        invalid = {**self.budget, "startedAt": "TIME_UNKNOWN"}
        with self.assertRaisesRegex(ValueError, "offset-aware"):
            clock.command_budget(None, saved_budget=invalid, minutes=1)
