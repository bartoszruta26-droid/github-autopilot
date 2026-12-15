"""Read-only recovery must not turn an uncertain commit into a new write."""
from copy import deepcopy
import unittest

from autopilot.checkpoint import plan_resume

HEAD = "a" * 40
OTHER = "b" * 40


class CheckpointReadbackPriorityTests(unittest.TestCase):
    def test_blocked_task_with_observed_commit_is_verified_before_a_ready_task(self):
        pending = {"id": "new-task", "state": "READY", "dependsOn": [],
                   "acceptance": ["review fixture"], "evidence": []}
        debt = {"id": "recorded-task", "state": "BLOCKED", "dependsOn": [],
                "acceptance": ["verify fixture"], "evidence": [],
                "operationKey": "recorded-op", "commitSha": "c" * 40}
        snapshot = {"head": HEAD, "tasks": [pending, debt]}
        before = deepcopy(snapshot)
        self.assertEqual(plan_resume(snapshot, observed_head=OTHER),
                         {"action": "RECONCILE_HEAD", "taskId": None})
        for seen in ((), ("recorded-op",)):
            with self.subTest(seen=seen):
                self.assertEqual(plan_resume(snapshot, observed_head=HEAD,
                                             confirmed_operations=seen),
                                 {"action": "VERIFY_REMOTE", "taskId": "recorded-task"})
                self.assertEqual(snapshot, before)


if __name__ == "__main__":
    unittest.main()
