"""Local planner fixtures: inability to write does not erase a known effect."""
import unittest

from autopilot.continuity import decide_run
from autopilot.next_task import choose_next

SHA="a"*40


def task(id_, **changes):
    return dict(id=id_, state="READY", dependsOn=[], acceptance=["fixture"],
                evidence=[], **changes)


class ResourceBlockedRecoveryTests(unittest.TestCase):
    def test_known_effect_is_verified_but_blocked_new_write_is_not_dispatched(self):
        snapshot = dict(version=1, repository="fixture/queue", branch="dev",
                        head=SHA, tasks=[task("previous", operationKey="observed-key"),
                                         task("independent")])
        opts=dict(observed_head=SHA,blocked_tasks=["previous"])
        for entry in (choose_next,decide_run):
            with self.subTest(entry=entry.__name__):
                known=entry(snapshot,confirmed_operations=["observed-key"],**opts)
                self.assertEqual((known["action"],known["taskId"]),("VERIFY_EXISTING","previous"))
                unknown=entry(snapshot,confirmed_operations=[],**opts)
                self.assertEqual((unknown["action"],unknown["taskId"]),("EXECUTE","independent"))

    def test_resource_blocker_needs_evidence_to_be_a_terminal_result(self):
        snapshot = dict(version=1, repository="fixture/queue", branch="dev",
                        head=SHA, tasks=[task("previous")])
        opts=dict(observed_head=SHA,blocked_tasks=["previous"],scope_exhausted=True)
        review=decide_run(snapshot,**opts)
        blocked=decide_run(snapshot,blocker_evidence="recorded local fixture",**opts)
        self.assertEqual((review["action"],review["terminal"]),("REVIEW_BLOCKERS",False))
        self.assertEqual((blocked["action"],blocked["terminal"]),("BLOCKED",True))
        self.assertIsNone(blocked["taskId"])
