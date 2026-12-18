"""Explicit planner scope is required for every observed worker."""
from copy import deepcopy
import unittest

from autopilot.parallel_wave import plan_wave


class ScopeInventoryTest(unittest.TestCase):
    def test_inactive_worker_needs_explicit_scope_without_affecting_valid_assignment(self):
        head = "a" * 40
        tasks = [dict(taskId="fixture", repository="example/fixture", branch="work",
                      head=head, observedHead=head, dependenciesVerified=True, priority=1)]
        workers = [dict(workerId="ready", available=True, authorized=True),
                   dict(workerId="inactive", available=False, authorized=True)]
        ready_scope = [("example/fixture", "work")]
        for scopes in ({"ready": ready_scope}, {"ready": ready_scope, "unknown": []}):
            with self.subTest(worker_ids=list(scopes)):
                before = deepcopy((tasks, workers, scopes))
                with self.assertRaisesRegex(ValueError, "Explicit scope for every observed worker"):
                    plan_wave(tasks, workers, authorized=True, worker_scopes=scopes)
                self.assertEqual((tasks, workers, scopes), before)

        explicit = {"ready": ready_scope, "inactive": []}
        result = plan_wave(tasks, workers, authorized=True, worker_scopes=explicit)
        self.assertEqual(result["observedAvailableWorkers"], 1)
        self.assertEqual(result["execution"], "ADVISORY_ONLY")
        self.assertEqual(result["deferred"], {})
        self.assertEqual([x["workerId"] for x in result["assignments"]], ["ready"])
