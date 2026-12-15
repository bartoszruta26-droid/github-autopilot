"""An observed effect belongs to its exact recorded operation key."""
from itertools import permutations
import unittest

from autopilot.next_task import choose_next


SHA = "a" * 40


def task(task_id, key, *, state="READY", priority=50):
    return {
        "id": task_id, "state": state, "dependsOn": [], "acceptance": ["test"],
        "evidence": [], "operationKey": key, "priority": priority,
    }


class OperationEvidenceIdentityTests(unittest.TestCase):
    def choose(self, rows, observed_keys):
        return choose_next(
            {"repository": "o/r", "branch": "main", "head": SHA, "tasks": rows},
            observed_head=SHA, confirmed_operations=observed_keys,
        )

    def test_similar_operation_keys_do_not_inherit_evidence(self):
        rows = [
            task("a-prefix", "write-topic", priority=100),
            task("b-case", "write-topic-AB", priority=90),
            task("c-exact", "write-topic-ab", state="BLOCKED"),
        ]
        for order in permutations(rows):
            with self.subTest(order=[row["id"] for row in order]):
                self.assertEqual(self.choose(list(order), ["write-topic-ab"]),
                                 {"action": "VERIFY_EXISTING", "taskId": "c-exact"})
                self.assertEqual(self.choose(list(order), ["write-topic-abc"]),
                                 {"action": "EXECUTE", "taskId": "a-prefix"})
