"""Distinguish absent scope observations from explicitly empty scopes."""
import unittest

from autopilot.parallel_wave import plan_wave


class EmptyScopeTests(unittest.TestCase):
    def test_explicit_empty_scope_is_not_the_unscoped_advisory_mode(self):
        tasks = [dict(taskId="draft-one", repository="example/fixture", branch="draft",
                      head="a"*40, observedHead="a"*40,
                      dependenciesVerified=True, priority=10)]
        workers = [dict(workerId="fixture", available=True, authorized=True)]
        for scopes, expected, deferred in (
            (None, ["fixture"], {}),
            ({"fixture": []}, [], {"draft-one": "NO_AUTHORIZED_RESOURCE_SLOT"}),
            ({"fixture": [("example/fixture", "draft")]}, ["fixture"], {}),
        ):
            with self.subTest(scopes=scopes):
                result = plan_wave(tasks, workers, authorized=True, worker_scopes=scopes)
                self.assertEqual([row["workerId"] for row in result["assignments"]], expected)
                self.assertEqual(result["deferred"], deferred)
                self.assertEqual(result["observedAvailableWorkers"], 1)
                self.assertEqual(result["execution"], "ADVISORY_ONLY")

    def test_empty_scope_mapping_still_requires_each_observed_worker(self):
        workers = [dict(workerId="fixture", available=False, authorized=True)]
        with self.assertRaisesRegex(ValueError, "scope for every observed worker"):
            plan_wave([], workers, authorized=True, worker_scopes={})
        self.assertEqual(
            plan_wave([], workers, authorized=True,
                      worker_scopes={"fixture": []})["observedAvailableWorkers"], 0)


if __name__ == "__main__":
    unittest.main()
