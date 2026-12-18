"""Local dependency evidence gates recovery of a previously observed operation."""
from copy import deepcopy
import unittest

from autopilot.checkpoint import plan_resume

HEAD = "a" * 40


class RecoveryLocalDependencyTests(unittest.TestCase):
    def test_receipt_waits_for_local_prerequisite_then_requests_readback(self):
        for state in ("READY", "BLOCKED"):
            with self.subTest(state=state):
                task = {"id": "export", "state": state, "dependsOn": ["prepare"],
                        "operationKey": "fixture-export", "acceptance": ["receipt"],
                        "evidence": []}
                dep = {"id": "prepare", "state": "READY", "dependsOn": [],
                       "acceptance": ["fixture input"], "evidence": []}
                checkpoint = {"head": HEAD, "tasks": [task, dep]}
                before = deepcopy(checkpoint)
                receipt = {"fixture-export"}
                self.assertEqual(plan_resume(checkpoint, HEAD, receipt),
                                 {"action": "EXECUTE", "taskId": "prepare"})
                self.assertEqual(checkpoint, before)
                dep.update(state="DONE", evidence=["verified fixture input"])
                before = deepcopy(checkpoint)
                self.assertEqual(plan_resume(checkpoint, HEAD, receipt),
                                 {"action": "VERIFY_EXISTING", "taskId": "export"})
                self.assertEqual(checkpoint, before)
