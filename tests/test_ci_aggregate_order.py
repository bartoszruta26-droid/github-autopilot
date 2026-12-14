"""Mixed CI evidence stays deterministic and retains every required workflow."""
from copy import deepcopy
from itertools import permutations
import unittest

from autopilot.ci_diagnostics import diagnose_required_workflows

HEAD = "a" * 40
STAMP = "2026-12-14T20:00:00Z"


class CiAggregateOrderTests(unittest.TestCase):
    def test_partial_evidence_cannot_hide_missing_or_changed_workflow(self):
        first = {"id": 201, "workflow_id": 11, "head_sha": HEAD, "run_attempt": 1,
                 "status": "completed", "conclusion": "success", "updated_at": STAMP}
        rerun = {**first, "id": 203, "workflow_id": 13}
        stable = {"run": first, "runAfter": deepcopy(first), "jobsComplete": True,
                  "jobs": [{"id": 301, "run_id": 201, "run_attempt": 1, "head_sha": HEAD,
                            "name": "unit", "status": "completed", "conclusion": "success"}]}
        changed = {"run": rerun, "runAfter": {**rerun, "run_attempt": 2},
                   "jobsComplete": True, "jobs": []}
        expected = [(11, "PASS", "REQUIRED_JOBS_PASSED", [301]),
                    (12, "MISSING", "NO_OBSERVED_RUN", []),
                    (13, "INCOMPLETE", "RUN_CHANGED_DURING_OBSERVATION", [])]
        for order in permutations((11, 12, 13)):
            for observed in permutations(((11, stable), (13, changed))):
                with self.subTest(order=order, observed=[key for key, _ in observed]):
                    requirements = {workflow: ["unit"] for workflow in order}
                    observations = deepcopy(dict(observed))
                    original = deepcopy((requirements, observations))
                    result = diagnose_required_workflows(
                        HEAD, requirements=requirements, observations=observations)
                    self.assertFalse(result["allRequiredPassed"])
                    self.assertEqual([(row["workflowId"], row["state"], row["reason"],
                                       row["requiredJobIds"]) for row in result["workflows"]],
                                     expected)
                    self.assertEqual((requirements, observations), original)


if __name__ == "__main__":
    unittest.main()
