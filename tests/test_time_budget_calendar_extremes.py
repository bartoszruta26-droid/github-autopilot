"""Synthetic clock readings must not wrap outside the representable calendar."""
from copy import deepcopy
import unittest

from autopilot.time_budget import observe_budget, start_budget


class CalendarExtremesTest(unittest.TestCase):
    def test_bad_utc_conversion_is_rejected_at_both_calendar_edges(self):
        for observation in ("0001-01-01T00:00:00+00:01", "9999-12-31T23:59:59-00:01"):
            with self.subTest(observation=observation):
                with self.assertRaisesRegex(ValueError, "Invalid clock observation"):
                    start_budget(observation, minutes=1)

    def test_duration_that_overflows_last_supported_date_does_not_start(self):
        with self.assertRaisesRegex(ValueError, "Unrepresentable command deadline"):
            start_budget("9999-12-31T23:59:31Z", minutes=1)

    def test_the_first_exact_utc_instant_can_still_start_a_budget(self):
        state = start_budget("0001-01-01T00:01:00+00:01", minutes=1)
        self.assertEqual(state["startedAt"], "0001-01-01T00:00:00+00:00")
        self.assertEqual(state["deadlineAt"], "0001-01-01T00:01:00+00:00")

    def test_valid_deadline_at_last_representable_microsecond_is_exact(self):
        budget = start_budget("9999-12-31T23:58:00Z",
                              until="9999-12-31T23:58:59.999999-00:01")
        original = deepcopy(budget)
        state = observe_budget(budget, "9999-12-31T23:59:59.999999Z")
        self.assertEqual((state["state"],state["remainingSeconds"]), ("TIME_END",0))
        self.assertEqual(budget, original)
