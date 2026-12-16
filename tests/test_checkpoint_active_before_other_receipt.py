"""An active operation is reconciled before using another task's receipt."""
from copy import deepcopy
from itertools import permutations
import unittest

from autopilot.checkpoint import plan_resume


HEAD = "a" * 40


def task(task_id, state, **extra):
    return dict(id=task_id, state=state, dependsOn=[], acceptance=["fixture"],
                evidence=[], operationKey=f"{task_id}-operation", **extra)


class ActiveReceiptPriorityTest(unittest.TestCase):
    def test_active_then_unverified_commit_then_confirmed_receipt(self):
        for state, expected in (
            ("ACTIVE", ("RECONCILE_ACTIVE", "active-task")),
            ("BLOCKED", ("VERIFY_REMOTE", "verify-task")),
        ):
            for order in permutations([
                task("confirmed-task", "BLOCKED"),
                task("verify-task", "BLOCKED", commitSha="b" * 40),
                task("active-task", state),
            ]):
                with self.subTest(state=state, order=[item["id"] for item in order]):
                    checkpoint = {"head": HEAD, "tasks": list(order)}
                    before = deepcopy(checkpoint)
                    result = plan_resume(checkpoint, HEAD, ("confirmed-task-operation",))
                    self.assertEqual(result, dict(action=expected[0], taskId=expected[1]))
                    self.assertEqual(checkpoint, before)

        checkpoint = {
            "head": HEAD,
            "tasks": [task("confirmed-task", "BLOCKED"), task("active-task", "BLOCKED")],
        }
        before = deepcopy(checkpoint)
        self.assertEqual(plan_resume(checkpoint, HEAD, ("confirmed-task-operation",)),
                         dict(action="VERIFY_EXISTING", taskId="confirmed-task"))
        self.assertEqual(checkpoint, before)
