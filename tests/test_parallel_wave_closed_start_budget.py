"""Observed workers cannot create starts once the start budget is gone."""
import unittest

from autopilot.parallel_wave import plan_wave


class ClosedStartBudgetTests(unittest.TestCase):
    def test_zero_starts_is_not_an_unknown_or_unlimited_budget(self):
        rows = [
            {"taskId": name, "repository": "owner/repo", "branch": name,
             "head": "a" * 40, "observedHead": "a" * 40,
             "dependenciesVerified": True, "priority": priority}
            for name, priority in [("alpha", 8), ("beta", 3)]
        ]
        workers = [
            {"workerId": name, "available": True, "authorized": True}
            for name in ("worker-a", "worker-b")
        ]
        def plan(starts):
            return plan_wave(rows, workers, authorized=True, max_parallel=2,
                             remaining_starts=starts, remaining_seconds=30,
                             estimates={"alpha": 15, "beta": 15})

        exhausted = plan(0)
        self.assertEqual(exhausted["observedAvailableWorkers"], 2)
        self.assertEqual(exhausted["assignments"], [])
        self.assertEqual(exhausted["deferred"], {"alpha": "START_LIMIT", "beta": "START_LIMIT"})
        self.assertEqual(exhausted["execution"], "ADVISORY_ONLY")

        one = plan(1)
        self.assertEqual([x["taskId"] for x in one["assignments"]], ["alpha"])
        self.assertEqual(one["deferred"], {"beta": "START_LIMIT"})
        self.assertEqual([x["taskId"] for x in plan(None)["assignments"]], ["alpha", "beta"])
