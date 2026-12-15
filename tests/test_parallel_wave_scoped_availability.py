"""Offline observations only: a matching scope is not a live slot."""
import unittest

from autopilot.parallel_wave import plan_wave


class ScopedAvailabilityTests(unittest.TestCase):
    def test_only_effective_workers_contribute_to_their_observed_scopes(self):
        repo = "fixture/planner"
        rows = [dict(taskId=branch, repository=repo, branch=branch, head="a" * 40,
                     observedHead="a" * 40, dependenciesVerified=True, priority=2-i)
                for i, branch in enumerate(("blocked", "ready"))]
        workers = [dict(workerId=wid, available=available, authorized=authorized)
                   for wid, available, authorized in (
                       ("offline", False, True), ("unapproved", True, False),
                       ("available", True, True))]
        scopes = {"offline": [(repo, "blocked")], "unapproved": [(repo, "blocked")],
                  "available": [(repo, "ready")]}
        for first in (workers, list(reversed(workers))):
            with self.subTest(order=[w["workerId"] for w in first]):
                result = plan_wave(rows, first, worker_scopes=scopes,
                                   max_parallel=2, authorized=True)
                self.assertEqual(result["deferred"], {"blocked": "NO_AUTHORIZED_RESOURCE_SLOT"})
                self.assertEqual([(a["taskId"], a["workerId"]) for a in result["assignments"]],
                                 [("ready", "available")])
                self.assertEqual(result["observedAvailableWorkers"], 1)
                self.assertEqual(result["execution"], "ADVISORY_ONLY")
