"""A terminal blocked task stays blocked unless its exact operation is confirmed."""
from copy import deepcopy
import unittest

from autopilot.checkpoint import plan_resume

HEAD = "a" * 40


class CheckpointTerminalReceiptIdentityTest(unittest.TestCase):
    def test_receipt_identity_is_exact_before_existing_operation_verification(self):
        item = {"id":"fixture", "state":"BLOCKED", "dependsOn":[],
                "acceptance":["review fixture"], "evidence":[],
                "operationKey":"fixture-op"}
        snapshot = {"head":HEAD, "tasks":[item]}
        before = deepcopy(snapshot)
        for receipt in ("fixture", "fixture-op-other", "Fixture-op"):
            with self.subTest(receipt=receipt):
                self.assertEqual(plan_resume(snapshot, HEAD, (receipt,)),
                                 {"action":"BLOCKED", "taskId":None})
                self.assertEqual(snapshot, before)
        self.assertEqual(plan_resume(snapshot, HEAD, ("fixture-op",)),
                         {"action":"VERIFY_EXISTING", "taskId":"fixture"})
        self.assertEqual(snapshot, before)
