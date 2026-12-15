"""Regression checks for resource identity in the offline advisory planner."""
import unittest

from autopilot.parallel_wave import plan_wave


class ResourceIdentityTests(unittest.TestCase):
    def test_occupancy_normalizes_repo_without_folding_branch_case(self):
        def item(tid, repo, branch):
            return {"taskId": tid, "repository": repo, "branch": branch,
                    "head": "a" * 40, "observedHead": "a" * 40,
                    "dependenciesVerified": True, "priority": 1}

        tasks = [item("busy", "Demo/Example", "Draft"),
                 item("distinct", "DEMO/example", "draft")]
        workers = [{"workerId": "local", "available": True, "authorized": True}]
        result = plan_wave(tasks, workers, authorized=True,
                           occupied=[("demo/EXAMPLE", "Draft")],
                           worker_scopes={"local": [("DEMO/Example", "Draft"),
                                                    ("demo/EXAMPLE", "draft")]})
        self.assertEqual(result["execution"], "ADVISORY_ONLY")
        self.assertEqual(result["deferred"], {"busy": "BRANCH_OCCUPIED"})
        self.assertEqual(result["assignments"], [
            {"taskId": "distinct", "workerId": "local", "repository": "demo/example",
             "branch": "draft", "head": "a" * 40}])
