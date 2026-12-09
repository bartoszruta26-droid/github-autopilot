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

    def test_fresh_budget_parses_only_distinct_observations(self):
        for observed, receipt, until, source, state, parsed in (
            ("2026-12-08T22:00:00Z", None, None, "FIRST_OBSERVATION", "RUNNING", 1),
            ("2026-12-08T23:00:00+01:00", None, "2026-12-08T22:01:00Z",
             "FIRST_OBSERVATION", "RUNNING", 2),
            (None, "2026-12-08T22:00:00Z", None, "COMMAND_RECEIPT", "OBSERVE_CLOCK", 1),
            ("2026-12-08T22:00:59Z", "2026-12-08T22:00:00Z", "2026-12-08T22:01:00Z",
             "COMMAND_RECEIPT", "RUNNING", 3),
            ("2026-12-08T22:01:00Z", "2026-12-08T22:00:00Z", "2026-12-08T22:01:00Z",
             "COMMAND_RECEIPT", "TIME_END", 3),
            ("2026-12-08T21:59:59Z", "2026-12-08T22:00:00Z", None,
             "COMMAND_RECEIPT", "CLOCK_REGRESSED", 2),
        ):
            with self.subTest(state=state, source=source, until=until), patch.object(
                clock, "_instant", wraps=clock._instant
            ) as read:
                result = clock.command_budget(observed, command_started_at=receipt, until=until)
                self.assertEqual(result["state"], state)
                self.assertEqual(result["startSource"], source)
                self.assertEqual(result["budget"]["startedAt"], "2026-12-08T22:00:00+00:00")
                self.assertEqual(read.call_count, parsed)
            self.assertTrue(clock.validate_budget(result["budget"]))

    def test_fresh_budget_still_rejects_nonpositive_or_overlong_intervals(self):
        for deadline in ("2026-12-08T22:00:00Z", "2026-12-09T22:00:00.000001Z"):
            with self.subTest(deadline=deadline), self.assertRaisesRegex(ValueError, "Invalid budget interval"):
                clock.command_budget("2026-12-08T22:00:00Z", until=deadline)

    def test_new_provider_hold_does_not_reparse_its_own_serialization(self):
        for delay, expected in ((0, "22:00:00"), (60, "22:01:00")):
            with self.subTest(delay=delay), patch.object(clock, "_instant", wraps=clock._instant) as read:
                hold = clock.make_retry_after("2026-12-08T23:00:00+01:00", delay, "synthetic-hold")
                self.assertEqual(hold["notBefore"], f"2026-12-08T{expected}+00:00")
                self.assertEqual(read.call_count, 1)
            self.assertTrue(clock.validate_retry_after(hold))
        for evidence in ("", "line\nbreak", "_" * 257, None):
            with self.subTest(evidence=evidence), self.assertRaisesRegex(ValueError, "evidence identity"):
                clock.make_retry_after("2026-12-08T22:00:00Z", 5, evidence)
