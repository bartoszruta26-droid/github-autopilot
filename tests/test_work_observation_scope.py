"""Synthetic Work receipts stay in their exact scope, without host calls."""
import unittest

from autopilot.work_orchestration import (
    julia_gateway, work_dispatcher, work_monitor, work_orchestrator,
)


class ObservationScopeTests(unittest.TestCase):
    def test_completion_receipt_requires_every_identity_field(self):
        order = dict(orderId="order-a", sessionId="session-a", taskId="task-a",
                     operationKey="fixture-op-a", repository="owner/repo",
                     branch="topic/Ab", head="a"*40, revision=2,
                     scope="fixture", criteria=["test fixture"])
        ready = work_orchestrator(julia_gateway(order, authorized=True))
        pending = work_dispatcher(ready, authorized=True, native_available=True,
                                  julia_available=False, confirmation_required=False)
        receipt = {key: order[key] for key in (
            "orderId", "sessionId", "taskId", "operationKey", "repository",
            "branch", "head", "revision",
        )}
        receipt.update(workId="worker-receipt-a", attempt=pending["attempts"],
                       status="SUCCEEDED", resultHead="b"*40)
        alternatives = dict(orderId="order-b", sessionId="session-b", taskId="task-b",
                            operationKey="fixture-op-b", repository="owner/other",
                            branch="topic/ab", head="c"*40, revision=1,
                            attempt=0)
        for key, value in alternatives.items():
            with self.subTest(field=key):
                self.assertEqual(work_monitor(pending, {**receipt, key: value}), pending)
                self.assertEqual(pending["state"], "DISPATCH_PENDING")
                self.assertIsNone(pending["workId"])
        accepted = work_monitor(pending, receipt)
        self.assertEqual(accepted["state"], "VERIFY_PENDING")
        self.assertEqual(accepted["workId"], "worker-receipt-a")
        self.assertEqual(accepted["resultHead"], "b"*40)
        self.assertIsNone(pending["workId"])
