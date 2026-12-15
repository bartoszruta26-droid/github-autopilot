"""Protect repository scope and worker authorization in the advisory local planner."""
from copy import deepcopy
import unittest

from autopilot.parallel_wave import plan_wave


def task(key, repo, *, branch="dev"):
    return {"taskId": key, "repository": repo, "branch": branch,
            "head": "a" * 40, "observedHead": "a" * 40,
            "dependenciesVerified": True, "priority": 1}


class ScopeBoundaryTests(unittest.TestCase):
    def test_available_but_unauthorized_worker_cannot_fill_another_scope(self):
        tasks = [task("foreign", "Other/Example"), task("approved", "Team/Example")]
        workers = [{"workerId": "other", "available": True, "authorized": False},
                   {"workerId": "team", "available": True, "authorized": True}]
        scopes = {"other": [("other/example", "dev")], "team": [("team/example", "dev")]}
        before = deepcopy((tasks, workers, scopes))
        result = plan_wave(tasks, workers, worker_scopes=scopes, authorized=True,
                           max_parallel=2)
        self.assertEqual((tasks, workers, scopes), before)
        self.assertEqual(result["execution"], "ADVISORY_ONLY")
        self.assertEqual(result["observedAvailableWorkers"], 1)
        self.assertEqual(result["deferred"], {"foreign": "NO_AUTHORIZED_RESOURCE_SLOT"})
        assignment, = result["assignments"]
        self.assertEqual((assignment["taskId"], assignment["repository"], assignment["workerId"]),
                         ("approved", "team/example", "team"))

    def test_scope_alias_cannot_use_long_git_ref_in_place_of_a_branch(self):
        workers = [{"workerId": "team", "available": True, "authorized": True}]
        items = [task("approved", "Team/Example")]
        for name in ("refs/heads/dev", "refs/tags/dev"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "canonical"):
                plan_wave(items, workers, worker_scopes={"team": [("team/example", name)]},
                          authorized=True)


if __name__ == "__main__":
    unittest.main()
