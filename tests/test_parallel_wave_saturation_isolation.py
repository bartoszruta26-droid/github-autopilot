"""A deferred scope must not prevent a later independent advisory match."""
import unittest

from autopilot.parallel_wave import plan_wave


class ParallelWaveSaturationIsolationTest(unittest.TestCase):
    def test_saturated_worker_does_not_block_independent_reassignment(self):
        names = ("held", "deferred", "flex-a", "flex-b", "specialist")
        tasks = [dict(taskId=name, repository="example/project", branch=name,
                      head="a"*40, observedHead="a"*40,
                      dependenciesVerified=True, priority=100-i)
                 for i, name in enumerate(names)]
        scopes = {
            "w1": [("example/project", branch) for branch in ("held", "deferred")],
            "w2": [("example/project", branch) for branch in ("flex-a", "specialist")],
            "w3": [("example/project", branch) for branch in ("flex-a", "flex-b")],
            "w4": [("example/project", "flex-b")],
        }
        for order in (list(scopes), list(reversed(scopes))):
            with self.subTest(inventory=order):
                result = plan_wave(
                    tasks, [dict(workerId=wid, available=True, authorized=True) for wid in order],
                    worker_scopes=scopes, max_parallel=4, remaining_starts=4, authorized=True,
                )
                self.assertEqual([(row["taskId"], row["workerId"]) for row in result["assignments"]],
                                 [("held", "w1"), ("flex-a", "w3"), ("flex-b", "w4"),
                                  ("specialist", "w2")])
                self.assertEqual(result["deferred"], {"deferred": "NO_AUTHORIZED_RESOURCE_SLOT"})
                self.assertEqual(result["execution"], "ADVISORY_ONLY")
