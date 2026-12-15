"""A branch name and commit alone do not identify a planner resource."""
import unittest

from autopilot.parallel_wave import plan_wave


class CrossRepositoryWaveTests(unittest.TestCase):
    def test_equal_ref_names_and_commit_do_not_cross_repository_scopes(self):
        sha = "a"*40
        tasks = [
            dict(taskId=name, repository=f"demo/{name}", branch="draft",
                 head=sha, observedHead=sha, dependenciesVerified=True, priority=5)
            for name in ("one", "two", "three")
        ]
        workers = [dict(workerId=name, available=True, authorized=True)
                   for name in ("local-a","local-b","local-c")]
        scopes = {"local-a":[("demo/one","draft")],
                  "local-b":[("demo/two","draft")],
                  "local-c":[("demo/three","draft")]}
        result = plan_wave(tasks, workers, occupied=[("DEMO/ONE","draft")],
                           worker_scopes=scopes, max_parallel=3, authorized=True)
        self.assertEqual(result["deferred"], {"one":"BRANCH_OCCUPIED"})
        self.assertEqual(
            [(row["repository"],row["branch"],row["workerId"],row["head"])
             for row in result["assignments"]],
            [("demo/two","draft","local-b",sha),("demo/three","draft","local-c",sha)],
        )
        self.assertEqual(result["execution"], "ADVISORY_ONLY")

        limited = plan_wave(tasks, workers[:1], occupied=[("demo/one","draft")],
                            worker_scopes={"local-a":scopes["local-a"]}, authorized=True)
        self.assertEqual(limited["assignments"], [])
        self.assertEqual(limited["deferred"], {"one":"BRANCH_OCCUPIED",
            "two":"NO_AUTHORIZED_RESOURCE_SLOT","three":"NO_AUTHORIZED_RESOURCE_SLOT"})
