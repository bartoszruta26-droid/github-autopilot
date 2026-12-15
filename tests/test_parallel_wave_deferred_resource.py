"""A deferred recommendation does not claim a branch in an offline wave."""
import unittest

from autopilot.parallel_wave import plan_wave


class DeferredResourceTests(unittest.TestCase):
    def test_missing_estimate_does_not_reserve_a_branch(self):
        def task(tid, priority, branch):
            return {"taskId": tid, "priority": priority, "repository": "demo/fixture",
                    "branch": branch, "head": "a" * 40, "observedHead": "a" * 40,
                    "dependenciesVerified": True}

        result = plan_wave(
            [task("unestimated", 90, "shared"), task("ready", 80, "shared"),
             task("same-branch", 70, "shared"), task("independent", 60, "other")],
            [{"workerId": "first", "available": True, "authorized": True},
             {"workerId": "second", "available": True, "authorized": True}],
            authorized=True, max_parallel=2, remaining_seconds=30, reserve_seconds=5,
            estimates={"ready": 25, "same-branch": 15, "independent": 1},
        )
        self.assertEqual(result["execution"], "ADVISORY_ONLY")
        self.assertEqual([row["taskId"] for row in result["assignments"]], ["ready", "independent"])
        self.assertEqual(result["deferred"], {"unestimated": "ESTIMATE_MISSING",
                                              "same-branch": "BRANCH_OCCUPIED"})
