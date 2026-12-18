"""Exhausted write attempts allow read-only reconciliation, never another write."""
from copy import deepcopy
import unittest

from autopilot.checkpoint import MAX_OPERATION_ATTEMPTS, plan_resume

HEAD = "a" * 40


class CheckpointExhaustedReadbackTest(unittest.TestCase):
    def test_exact_receipt_can_be_checked_after_write_attempts_are_exhausted(self):
        for status in ("READY", "BLOCKED"):
            with self.subTest(status=status):
                row = {"id":"fixture", "state":status, "dependsOn":[],
                       "acceptance":["review the receipt"], "evidence":[],
                       "operationKey":"fixture-op", "attempts":MAX_OPERATION_ATTEMPTS}
                cp = {"head":HEAD, "tasks":[row]}
                before = deepcopy(cp)
                self.assertEqual(plan_resume(cp, HEAD),
                                 {"action":"BLOCKED", "taskId":None})
                self.assertEqual(plan_resume(cp, HEAD, ("fixture-op",)),
                                 {"action":"VERIFY_EXISTING", "taskId":"fixture"})
                self.assertEqual(cp, before)
