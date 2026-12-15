from copy import deepcopy
import unittest
from autopilot.ci_lanes import select_ci_lane
from autopilot.time_budget import start_budget

START="2026-12-05T12:00:00Z"
HEAD="a"*40
TREE="b"*40


class CILaneTests(unittest.TestCase):
    def setUp(self):
        self.pending={"repository":"o/r","branch":"one","sessionId":"s1",
            "headSha":HEAD,"treeSha":TREE,"taskId":"a","resources":["worktree-1","checkpoint-1"],
            "state":"PENDING_CI","budget":start_budget(START,minutes=32),
            "nextCheckAt":"2026-12-05T12:01:00Z","writeReconciled":True}
        self.ready={"repository":"o/r","branch":"two","sessionId":"s2","headSha":"c"*40,
            "taskId":"b","resources":["worktree-2","checkpoint-2"],"authorized":True,
            "isolationVerified":True,"dependenciesSatisfied":True,"providerEmbargo":False,
            "state":"READY","estimatedSeconds":30}

    def plan(self, candidates=None, **kw):
        return select_ci_lane(self.pending,[self.ready] if candidates is None else candidates,
            **{"observed_at":START,"observed_head":HEAD,"observed_tree":TREE,"authorized":True,**kw})

    def test_isolated_lane_preserves_pending_identity_and_deadline(self):
        old=deepcopy(self.pending)
        r=self.plan()
        self.assertEqual(r["action"],"SELECT_ISOLATED_TASK")
        self.assertEqual(r["candidate"]["branch"],"two")
        self.assertEqual(r["budget"],self.pending["budget"])
        self.assertFalse(r["providerCallsAuthorized"])
        self.assertEqual(self.pending,old)

    def test_shared_branch_session_resource_and_embargo_block(self):
        for change in ({"branch":"one"},{"sessionId":"s1"},{"resources":["checkpoint-1"]},
                       {"authorized":False},{"isolationVerified":False},
                       {"dependenciesSatisfied":False},{"providerEmbargo":True},{"state":"VERIFY"}):
            with self.subTest(change=change):
                self.assertEqual(self.plan([{**self.ready,**change}])["action"],
                                 "PRESERVE_PENDING_CI")

    def test_due_ci_and_unreconciled_write_have_precedence(self):
        self.assertEqual(self.plan(observed_at="2026-12-05T12:01:00Z")["action"],"RECHECK_CI")
        self.assertEqual(self.plan(observed_head="d"*40)["action"],"RECONCILE_PENDING")
        self.pending["writeReconciled"]=False
        self.assertEqual(self.plan()["action"],"RECONCILE_PENDING")

    def test_expired_unknown_and_authorization(self):
        self.assertEqual(self.plan(observed_at="2026-12-05T12:32:00Z")["action"],"TIME_END")
        self.assertEqual(self.plan(observed_at=None)["action"],"OBSERVE_CLOCK")
        with self.assertRaises(PermissionError):
            self.plan(authorized=False)


    def test_alias_and_next_check_window_cannot_bypass_isolation(self):
        with self.assertRaises(ValueError):
            self.plan([{**self.ready,"branch":"refs/heads/one"}])
        self.assertEqual(self.plan([{**self.ready,"estimatedSeconds":55}])["action"],
                         "PRESERVE_PENDING_CI")

    def test_lane_uses_current_commit_limit_and_respects_explicit_legacy_cap(self):
        self.pending["nextCheckAt"] = "2026-12-05T12:09:00Z"
        candidate = {**self.ready, "estimatedSeconds": 480}
        self.assertEqual(self.plan([candidate])["action"], "SELECT_ISOLATED_TASK")
        self.assertEqual(self.plan([candidate], per_commit_seconds=180)["action"],
                         "PRESERVE_PENDING_CI")
        self.pending["nextCheckAt"] = "2026-12-05T12:08:00Z"
        self.assertEqual(self.plan([candidate])["action"], "PRESERVE_PENDING_CI")
        self.pending["nextCheckAt"] = "2026-12-05T12:09:00Z"
        with self.assertRaises(ValueError):
            self.plan([{**candidate, "estimatedSeconds": 481}])
        for invalid in (True, 0, 481):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.plan(per_commit_seconds=invalid)

    def test_same_repository_task_cannot_be_replayed_on_another_lane(self):
        duplicate={**self.ready,"repository":"O/R","taskId":self.pending["taskId"]}
        result=self.plan([duplicate,self.ready])
        self.assertEqual(result["action"],"SELECT_ISOLATED_TASK")
        self.assertEqual(result["candidate"]["taskId"],self.ready["taskId"])
        self.assertEqual(self.plan([duplicate])["action"],"PRESERVE_PENDING_CI")

    def test_task_identity_is_scoped_to_repository(self):
        independent={**self.ready,"repository":"other/repo","taskId":self.pending["taskId"]}
        result=self.plan([independent])
        self.assertEqual(result["action"],"SELECT_ISOLATED_TASK")
        self.assertEqual(result["candidate"]["repository"],"other/repo")

    def test_independent_work_waits_for_exact_tree_readback(self):
        # A matching head does not substitute for a separate tree observation.
        for observed, action in ((None, "OBSERVE_PENDING_REF"),
                                 ("e"*40, "RECONCILE_PENDING"),
                                 (TREE, "SELECT_ISOLATED_TASK")):
            with self.subTest(tree=observed):
                result = self.plan(observed_tree=observed)
                self.assertEqual(result["action"], action)
                self.assertEqual(result["pendingHead"], HEAD)
                self.assertEqual(result["pendingTree"], TREE)
                self.assertEqual(result["nextCheckAt"], self.pending["nextCheckAt"])
                self.assertFalse(result["providerCallsAuthorized"])
                if observed != TREE:
                    self.assertIsNone(result["candidate"])
