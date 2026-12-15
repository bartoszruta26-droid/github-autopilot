"""Keep observed Git branch spelling in advisory resource matching."""
import unittest

from autopilot.parallel_wave import plan_wave


def task(task_id, branch, priority):
    return {
        "taskId": task_id, "repository": "Owner/Repo", "branch": branch,
        "head": "a" * 40, "observedHead": "a" * 40,
        "dependenciesVerified": True, "priority": priority,
    }


class BranchCaseTests(unittest.TestCase):
    def test_repository_alias_merges_but_branch_case_does_not(self):
        result = plan_wave(
            [task("upper", "Work", 9), task("lower", "work", 1)],
            [{"workerId": "w1", "available": True, "authorized": True}],
            occupied=[("OWNER/REPO", "Work")],
            worker_scopes={"w1": [("owner/repo", "work")]},
            authorized=True,
        )
        self.assertEqual(result["deferred"], {"upper": "BRANCH_OCCUPIED"})
        self.assertEqual(result["assignments"], [
            {"taskId": "lower", "workerId": "w1", "repository": "owner/repo",
             "branch": "work", "head": "a" * 40},
        ])
        self.assertEqual(result["execution"], "ADVISORY_ONLY")

    def test_worker_scope_does_not_match_different_branch_case(self):
        result = plan_wave(
            [task("upper", "Work", 9), task("lower", "work", 1)],
            [{"workerId": "w1", "available": True, "authorized": True}],
            worker_scopes={"w1": [("owner/repo", "work")]},
            authorized=True,
        )
        self.assertEqual(result["deferred"], {"upper": "NO_AUTHORIZED_RESOURCE_SLOT"})
        self.assertEqual([row["taskId"] for row in result["assignments"]], ["lower"])
