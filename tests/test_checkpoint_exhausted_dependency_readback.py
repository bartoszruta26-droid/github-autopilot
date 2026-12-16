"""A local prerequisite still gates readback after the write budget is exhausted."""
from copy import deepcopy
import unittest

from autopilot.checkpoint import MAX_OPERATION_ATTEMPTS, plan_resume


HEAD = "a" * 40


class ExhaustedDependencyReadbackTests(unittest.TestCase):
    def test_receipt_reads_only_after_dependency_is_done(self):
        for state in ("READY", "BLOCKED"):
            target = {"id": "export", "state": state, "dependsOn": ["prepare"],
                      "acceptance": ["fixture receipt"], "evidence": [],
                      "operationKey": "fixture-export", "attempts": MAX_OPERATION_ATTEMPTS}
            prerequisite = {"id": "prepare", "state": "READY", "dependsOn": [],
                            "acceptance": ["fixture inputs"], "evidence": []}
            for reverse in (False, True):
                for done in (False, True):
                    dep = dict(prerequisite)
                    if done:
                        dep.update(state="DONE", evidence=["verified fixture inputs"])
                    tasks = [target, dep] if not reverse else [dep, target]
                    checkpoint = {"head": HEAD, "tasks": deepcopy(tasks)}
                    for receipts in ((), ("fixture-export-extra",), ("fixture-export",)):
                        with self.subTest(state=state, reverse=reverse, done=done, receipts=receipts):
                            before = deepcopy(checkpoint)
                            if not done:
                                expected = {"action": "EXECUTE", "taskId": "prepare"}
                            elif receipts == ("fixture-export",):
                                expected = {"action": "VERIFY_EXISTING", "taskId": "export"}
                            else:
                                expected = {"action": "BLOCKED", "taskId": None}
                            self.assertEqual(plan_resume(checkpoint, HEAD, receipts), expected)
                            self.assertEqual(checkpoint, before)
