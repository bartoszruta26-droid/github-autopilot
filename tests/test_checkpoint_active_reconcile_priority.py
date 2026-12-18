"""A pending attempt must be reconciled before another planned operation."""
from copy import deepcopy
from itertools import permutations
import unittest

from autopilot.checkpoint import plan_resume


HEAD = "a" * 40


def task(task_id, state, **fields):
    return dict(id=task_id, state=state, dependsOn=[],
                acceptance=["synthetic review"], evidence=[], **fields)


class ActiveReconcilePriorityTest(unittest.TestCase):
    def test_active_attempt_wins_over_pending_verification_and_new_work(self):
        items = [
            task("unresolved", "ACTIVE", operationKey="fixture-active", attempts=1),
            task("prior-write", "BLOCKED", commitSha="b" * 40),
            task("independent", "READY"),
        ]
        for order in permutations(items):
            state = {"head": HEAD, "tasks": deepcopy(list(order))}
            with self.subTest(order=[item["id"] for item in order]):
                before = deepcopy(state)
                self.assertEqual(
                    plan_resume(state, observed_head=HEAD),
                    {"action": "RECONCILE_ACTIVE", "taskId": "unresolved"},
                )
                self.assertEqual(state, before)
