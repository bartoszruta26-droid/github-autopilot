"""A report can relabel instants, but cannot rewrite its saved deadline."""
import unittest
from copy import deepcopy

from autopilot.run_reporting import summarize_runs
from autopilot.time_budget import start_budget, observe_budget
from test_run_reporting import run


class ReportBudgetIdentityTests(unittest.TestCase):
    def test_timezone_representation_is_not_a_new_budget(self):
        row = run()
        budget = start_budget("2026-12-03T18:00:00Z", minutes=10)
        before = observe_budget(budget, "2026-12-03T18:00:30Z")["budget"]
        row["baseline"]["timeBudget"] = before
        row["checkpoint"]["timeBudget"] = {
            "startedAt": "2026-12-03T19:00:00+01:00",
            "deadlineAt": "2026-12-03T19:10:00+01:00",
            "lastObservedAt": "2026-12-03T19:01:00+01:00",
        }
        def summary(record):
            return summarize_runs([record], authorized=True, observation="SYNTHETIC")
        accepted = summary(row)
        self.assertEqual(accepted["verifiedUnits"], 1)
        self.assertEqual(accepted["summedRunSeconds"]["total"], 60)
        for field,value in [
            ("deadlineAt","2026-12-03T19:10:00.000001+01:00"),
            ("lastObservedAt","2026-12-03T19:00:29.999999+01:00"),
            ("startedAt","2026-12-03T19:00:00.000001+01:00"),
        ]:
            with self.subTest(field=field):
                altered=deepcopy(row)
                altered["checkpoint"]["timeBudget"][field]=value
                with self.assertRaisesRegex(ValueError,"Saved time budget changed"):
                    summary(altered)
        missing=deepcopy(row)
        del missing["checkpoint"]["timeBudget"]
        with self.assertRaisesRegex(ValueError,"Saved time budget changed"):
            summary(missing)
