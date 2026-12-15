"""Terminal resume decisions require evidence, not merely an empty ready queue."""
from copy import deepcopy
import unittest

from autopilot.checkpoint import MAX_OPERATION_ATTEMPTS, plan_resume

HEAD = "a" * 40


def task(task_id, state="READY", **fields):
    return {"id": task_id, "state": state, "dependsOn": [],
            "acceptance": ["fixture review"], "evidence": [], **fields}


class CheckpointTerminalOutcomeTests(unittest.TestCase):
    def decision(self, *tasks):
        state = {"head": HEAD, "tasks": list(tasks)}
        before = deepcopy(state)
        result = plan_resume(state, observed_head=HEAD)
        self.assertEqual(state, before)
        return result

    def test_exhausted_attempts_block_instead_of_completing_or_rescheduling(self):
        earlier = task("review", "DONE", evidence=["review receipt"])
        pending = task("followup", dependsOn=["review"],
                       attempts=MAX_OPERATION_ATTEMPTS)
        self.assertEqual(self.decision(earlier, pending),
                         {"action": "BLOCKED", "taskId": None})
        pending["attempts"] -= 1
        self.assertEqual(self.decision(earlier, pending),
                         {"action": "EXECUTE", "taskId": "followup"})

    def test_complete_requires_every_task_and_distinct_acceptance_evidence(self):
        earlier = task("review", "DONE", evidence=["review receipt"])
        second = task("followup", "BLOCKED", dependsOn=["review"])
        self.assertEqual(self.decision(earlier, second),
                         {"action": "BLOCKED", "taskId": None})
        second.update(state="DONE", acceptance=["first", "second"],
                      evidence=["receipt one", "receipt two"])
        self.assertEqual(self.decision(earlier, second),
                         {"action": "COMPLETE", "taskId": None})
        second["evidence"] = ["same receipt", "same receipt"]
        with self.assertRaisesRegex(ValueError, "distinct evidence"):
            self.decision(earlier, second)


if __name__ == "__main__":
    unittest.main()
