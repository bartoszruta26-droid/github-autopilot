"""Selecting one task must not sort the full recovery inventory."""
import unittest
from unittest.mock import patch
from autopilot.next_task import choose_next

SHA = "a" * 40


def task(key, state, **kw):
    return dict(id=key, state=state, dependsOn=[], acceptance=["test"],
                evidence=[], **kw)


class NextSelectionCostTests(unittest.TestCase):
    def pick(self, rows, **kw):
        return choose_next(dict(repository="o/r", branch="main", head=SHA,
                                tasks=rows), observed_head=SHA, **kw)

    def test_selects_first_recovery_without_full_sort(self):
        rows = [task("v%04d" % i, "VERIFY") for i in reversed(range(100))]
        with patch("autopilot.next_task.sorted", create=True,
                   side_effect=AssertionError("full sort not needed")):
            self.assertEqual(self.pick(rows), {"action": "VERIFY_REMOTE",
                                               "taskId": "v0000"})

    def test_selects_known_effect_without_full_sort(self):
        rows = [task("r%04d" % i, "READY", operationKey="op%d" % i)
                for i in reversed(range(100))]
        with patch("autopilot.next_task.sorted", create=True,
                   side_effect=AssertionError("full sort not needed")):
            self.assertEqual(self.pick(rows, confirmed_operations=["op0", "op99"]),
                             {"action": "VERIFY_EXISTING", "taskId": "r0000"})
