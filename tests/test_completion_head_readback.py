"""A recorded DONE batch is not terminal until the branch readback agrees."""
from copy import deepcopy
import unittest

from autopilot.continuity import decide_run

HEAD = "a" * 40


def checkpoint():
    return {
        "repository": "example/project", "branch": "fixture", "head": HEAD,
        "tasks": [{
            "id": "review", "state": "DONE", "dependsOn": [],
            "acceptance": ["fixture review"], "evidence": ["fixture receipt"],
        }],
    }


class CompletionHeadReadbackTest(unittest.TestCase):
    def test_reaching_the_target_does_not_end_run_on_unconfirmed_head(self):
        state = checkpoint()
        before = deepcopy(state)
        for head, expected in ((None, "OBSERVE_HEAD"), ("b" * 40, "RECONCILE_HEAD")):
            with self.subTest(head=head):
                result = decide_run(
                    state, observed_head=head, target=1, verified_ids=["review"],
                    hard_limit=1, scope_exhausted=True,
                )
                self.assertEqual(result["action"], expected)
                self.assertIs(result["terminal"], False)
                self.assertIs(result["targetReached"], True)
                self.assertEqual(result["verifiedUnits"], 1)
                self.assertIsNone(result["taskId"])
                self.assertEqual(state, before)

    def test_matching_readback_distinguishes_goal_from_authorized_scope(self):
        state = checkpoint()
        before = deepcopy(state)
        for exhausted, expected, terminal in (
            (False, "PLAN_NEXT_GOAL", False),
            (True, "COMPLETE", True),
        ):
            with self.subTest(scope_exhausted=exhausted):
                result = decide_run(
                    state, observed_head=HEAD, target=1, verified_ids=["review"],
                    scope_exhausted=exhausted,
                )
                self.assertEqual(result["action"], expected)
                self.assertIs(result["terminal"], terminal)
                self.assertEqual(state, before)
