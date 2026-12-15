"""The maximum budget is an exact UTC span, not a calendar-day label."""
import unittest

from autopilot.time_budget import observe_budget, start_budget, validate_budget


class ExactBudgetSpanTests(unittest.TestCase):
    def test_leap_day_and_offset_change_preserve_the_exact_twenty_four_hour_limit(self):
        start = "2028-02-29T01:00:00.500000+01:00"
        end = "2028-03-01T05:45:00.500000+05:45"
        budget = start_budget(start, until=end)
        self.assertEqual(budget, start_budget(start, minutes=1440))
        self.assertEqual(budget["deadlineAt"], "2028-03-01T00:00:00.500000+00:00")

        almost = observe_budget(budget, "2028-03-01T05:45:00.499999+05:45")
        self.assertEqual(almost["state"], "RUNNING")
        self.assertEqual(almost["remainingSeconds"], 0)
        exact = observe_budget(almost["budget"], "2028-02-29T19:00:00.500000-05:00")
        self.assertEqual(exact["state"], "TIME_END")
        self.assertEqual(exact["elapsedSeconds"], 86400)

        too_long = "2028-03-01T05:45:00.500001+05:45"
        with self.assertRaisesRegex(ValueError, "Invalid budget interval"):
            start_budget(start, until=too_long)
        with self.assertRaisesRegex(ValueError, "Invalid budget interval"):
            validate_budget({**budget, "deadlineAt": too_long})
