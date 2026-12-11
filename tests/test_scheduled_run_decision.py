"""Regression: successful metadata reads are not a terminal run."""
import unittest
from autopilot.scheduled_start import scheduled_start_plan, scheduled_run_decision


class ScheduledRunDecisionTests(unittest.TestCase):
    def plan(self, **kw):
        return scheduled_start_plan(**{
            "github_available": True, "repo_access": True,
            "direct_first": True, "direct_authorized": True,
            "direct_scope_complete": True, "target_read": True, **kw})

    def decide(self, **kw):
        return scheduled_run_decision(self.plan(), **{
            "target_read": True, "stage": "standard",
            "write_authorized": True, "read_only": False, **kw})

    def test_metadata_audit_and_pr_reads_are_not_terminal(self):
        result = self.decide()
        self.assertEqual(result["observedOutcome"], "NO_VERIFIED_WORK")
        self.assertEqual(result["nextAction"], "READ_TARGET_FILE")
        self.assertFalse(result["reportAllowed"])

    def test_every_unfinished_stage_requires_action(self):
        for stage, action in (
                ("metadata", "READ_STANDARD"), ("standard", "READ_TARGET_FILE"),
                ("target", "PRODUCE_CONTENT"), ("content", "CHECK_CONTENT"),
                ("checked", "ATTEMPT_WRITE"), ("write_attempted", "RECONCILE_WRITE")):
            with self.subTest(stage=stage):
                result = self.decide(stage=stage)
                self.assertEqual(result["nextAction"], action)
                self.assertFalse(result["reportAllowed"])

    def test_partial_success_does_not_authorize_early_final(self):
        result = self.decide(stage="verified", verified_units=1)
        self.assertEqual(result["observedOutcome"], "WORK_VERIFIED")
        self.assertEqual(result["nextAction"], "READ_TARGET_FILE")
        self.assertFalse(result["reportAllowed"])

    def test_complete_only_when_scope_exhausted(self):
        result = self.decide(stage="verified", verified_units=1, remaining_tasks=False,
                             scope_evidence="All authorized task IDs independently reconciled")
        self.assertTrue(result["reportAllowed"])
        self.assertEqual(result["nextAction"], "REPORT_COMPLETE")

    def test_missing_blocker_evidence_requires_review(self):
        result = self.decide(dependent_blocked=True)
        self.assertEqual(result["nextAction"], "REVIEW_BLOCKER")
        self.assertFalse(result["reportAllowed"])

    def test_blocker_with_independent_work_does_not_end_run(self):
        result = self.decide(dependent_blocked=True, blocker_evidence="Observed denial",
                             independent_tasks_available=True)
        self.assertEqual(result["nextAction"], "SELECT_INDEPENDENT_TASK")
        self.assertFalse(result["reportAllowed"])

    def test_confirmed_blocker_can_end_run(self):
        result = self.decide(dependent_blocked=True, blocker_evidence="Observed denial")
        self.assertEqual(result["nextAction"], "REPORT_BLOCKED")
        self.assertTrue(result["reportAllowed"])

    def test_observed_deadline_and_unknown_clock_are_distinct(self):
        self.assertTrue(self.decide(within_budget=False,
                                    budget_evidence="Observed fixed deadline reached")["reportAllowed"])
        result = self.decide(within_budget=None)
        self.assertEqual(result["nextAction"], "OBSERVE_CLOCK")
        self.assertFalse(result["reportAllowed"])

    def test_actual_host_stop_requires_evidence(self):
        with self.assertRaises(ValueError):
            self.decide(stop_reason="HOST_LIMIT")
        result = self.decide(stop_reason="HOST_LIMIT", stop_evidence="Observed host termination")
        self.assertTrue(result["reportAllowed"])
        self.assertEqual(result["nextAction"], "REPORT_HOST_LIMIT")

    def test_write_authorization_and_read_only(self):
        result = self.decide(write_authorized=False, stage="checked")
        self.assertTrue(result["reportAllowed"])
        self.assertEqual(result["status"], "WRITE_NOT_AUTHORIZED")
        result = self.decide(write_authorized=False, read_only=True, stage="checked")
        self.assertEqual(result["nextAction"], "VERIFY_AUDIT_FINDINGS")
        self.assertFalse(result["reportAllowed"])

    def test_initialization_still_needs_target_read(self):
        result = scheduled_run_decision(self.plan(target_read=False),
            target_read=False, stage="metadata", write_authorized=True, read_only=False)
        self.assertEqual(result["nextAction"], "READ_TARGET")
        self.assertFalse(result["reportAllowed"])

    def test_reject_contradictory_evidence(self):
        for kw in ({"stage": "verified"}, {"within_budget": 1},
                   {"independent_tasks_available": True}, {"blocker_evidence": "orphan"}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.decide(**kw)


    def test_false_budget_without_evidence_cannot_stop(self):
        result = self.decide(within_budget=False)
        self.assertEqual(result["nextAction"], "OBSERVE_CLOCK")
        self.assertFalse(result["reportAllowed"])

    def test_completion_without_scope_evidence_requires_review(self):
        for stage, count in (("standard", 0), ("verified", 1)):
            with self.subTest(stage=stage):
                result = self.decide(stage=stage, verified_units=count,
                                     remaining_tasks=False)
                self.assertEqual(result["nextAction"], "REVIEW_SCOPE")
                self.assertFalse(result["reportAllowed"])

    def test_verified_noop_is_distinct_from_aborted_zero_work(self):
        result = self.decide(remaining_tasks=False,
                             scope_evidence="All scoped candidates already fixed")
        self.assertEqual(result["status"], "SCOPE_EXHAUSTED")
        self.assertEqual(result["observedOutcome"], "NO_VERIFIED_WORK")
        self.assertEqual(result["verifiedUnits"], 0)
        self.assertTrue(result["reportAllowed"])
        self.assertIsNone(result["resumeAction"])

    def test_stop_preserves_pending_write_for_reconciliation(self):
        for options in ({"within_budget": False,
                         "budget_evidence": "Observed deadline"},
                        {"stop_reason": "HOST_LIMIT",
                         "stop_evidence": "Observed host stop"},
                        {"write_authorized": False, "stop_reason": "USER_STOP",
                         "stop_evidence": "Observed user stop"}):
            with self.subTest(options=options):
                result = self.decide(stage="write_attempted", **options)
                self.assertTrue(result["reportAllowed"])
                self.assertTrue(result["pendingWrite"])
                self.assertEqual(result["resumeAction"], "RECONCILE_WRITE")

    def test_scope_and_budget_evidence_conflicts_rejected(self):
        for options in ({"scope_evidence": "Not exhausted"},
                        {"stage": "write_attempted", "remaining_tasks": False,
                         "scope_evidence": "Unresolved write"},
                        {"budget_evidence": "Not exhausted"}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.decide(**options)

    def test_global_access_denial_cannot_be_bypassed_by_independent_flag(self):
        plan = self.plan(repo_access=False, target_read=False)
        result = scheduled_run_decision(
            plan, target_read=False, stage="metadata", write_authorized=False,
            read_only=False, dependent_blocked=True,
            blocker_evidence="Observed repository access denial",
            independent_tasks_available=True)
        self.assertEqual(result["nextAction"], "REPORT_BLOCKED")
        self.assertTrue(result["reportAllowed"])


    def test_metadata_only_does_not_establish_exhausted_scope(self):
        with self.assertRaises(ValueError):
            self.decide(stage="metadata", remaining_tasks=False,
                        scope_evidence="Only HEAD and PR metadata observed")

    def test_verified_noop_does_not_require_new_write_permission(self):
        result = self.decide(remaining_tasks=False, write_authorized=False,
                             scope_evidence="All target candidates verified already fixed")
        self.assertEqual(result["status"], "SCOPE_EXHAUSTED")
        self.assertTrue(result["reportAllowed"])
        self.assertIsNone(result["resumeAction"])


    def test_pending_write_has_priority_over_independent_work(self):
        result = self.decide(stage="write_attempted", dependent_blocked=True,
                             blocker_evidence="Observed ambiguous write",
                             independent_tasks_available=True, reconciliation_access=True)
        self.assertFalse(result["reportAllowed"])
        self.assertTrue(result["pendingWrite"])
        self.assertEqual(result["nextAction"], "RECONCILE_WRITE")

    def test_revoked_write_permission_does_not_authorize_another_mutation(self):
        result = self.decide(stage="write_attempted", write_authorized=False)
        self.assertEqual(result["nextAction"], "RECONCILE_WRITE")
        self.assertTrue(result["pendingWrite"])
        self.assertFalse(result["reportAllowed"])


    def test_pending_write_with_unknown_read_access_reviews_blocker(self):
        result = self.decide(stage="write_attempted", dependent_blocked=True,
                             blocker_evidence="Observed write ambiguity",
                             independent_tasks_available=True)
        self.assertEqual(result["nextAction"], "REVIEW_BLOCKER")
        self.assertFalse(result["reportAllowed"])
        self.assertTrue(result["pendingWrite"])

    def test_denied_reconciliation_access_preserves_pending_write(self):
        result = self.decide(stage="write_attempted", dependent_blocked=True,
                             blocker_evidence="Observed read access denial",
                             reconciliation_access=False,
                             independent_tasks_available=True)
        self.assertTrue(result["reportAllowed"])
        self.assertEqual(result["nextAction"], "REPORT_BLOCKED")
        self.assertEqual(result["resumeAction"], "RECONCILE_WRITE")
        self.assertTrue(result["pendingWrite"])

    def test_reconciliation_access_requires_consistent_evidence(self):
        for options in ({"reconciliation_access": True},
                        {"stage": "write_attempted", "reconciliation_access": False},
                        {"stage": "write_attempted", "reconciliation_access": 1}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.decide(**options)


class CommittedRepairDecisionTests(unittest.TestCase):
    def decide(self, **kw):
        from autopilot.scheduled_start import committed_repair_decision
        sha = "a" * 40
        return committed_repair_decision(**{
            "repository": "owner/project", "branch": "repair/one",
            "commit_sha": sha, "observed_commit": sha, "content_match": True,
            "diff_in_scope": True, "tests_required": True,
            "ci_head": sha, "ci_status": "success", **kw})

    def test_pending_ci_never_counts_as_verified(self):
        for status in ("pending", "queued", "in_progress"):
            with self.subTest(status=status):
                result = self.decide(ci_status=status)
                self.assertEqual((result["state"], result["nextAction"]),
                                 ("VERIFY", "WAIT_VERIFY"))
                self.assertFalse(result["eligibleForVerifiedCount"])

    def test_missing_or_stale_ci_requires_exact_observation(self):
        for kw in ({"ci_head": None, "ci_status": None},
                   {"ci_head": "b" * 40}):
            with self.subTest(kw=kw):
                result = self.decide(**kw)
                self.assertEqual(result["nextAction"], "OBSERVE_EXACT_CI")
                self.assertFalse(result["verified"])

    def test_terminal_ci_without_a_head_requires_exact_observation(self):
        for status in ("failure", "cancelled", "skipped", "timed_out",
                       "neutral", "action_required"):
            with self.subTest(status=status):
                result = self.decide(ci_head=None, ci_status=status)
                self.assertEqual(result["nextAction"], "OBSERVE_EXACT_CI")
                self.assertFalse(result["eligibleForVerifiedCount"])

    def test_failed_or_interrupted_ci_remains_verify(self):
        for status, action in (("failure", "DIAGNOSE_CI"),
                               ("cancelled", "REVIEW_CI_BLOCKER"),
                               ("skipped", "REVIEW_CI_BLOCKER"),
                               ("timed_out", "REVIEW_CI_BLOCKER")):
            with self.subTest(status=status):
                result = self.decide(ci_status=status)
                self.assertEqual((result["state"], result["nextAction"]), ("VERIFY", action))
                self.assertFalse(result["eligibleForVerifiedCount"])

    def test_unconfirmed_write_has_priority_over_ci(self):
        result = self.decide(observed_commit=None)
        self.assertEqual((result["state"], result["nextAction"]),
                         ("ACTIVE", "RECONCILE_WRITE"))
        self.assertFalse(result["verified"])

    def test_successful_ci_cannot_override_bad_diff(self):
        for kw in ({"content_match": False}, {"diff_in_scope": False}):
            result = self.decide(**kw)
            self.assertEqual(result["nextAction"], "REVIEW_COMMITTED_DIFF")
            self.assertFalse(result["eligibleForVerifiedCount"])

    def test_exact_verified_receipt_is_eligible_for_count(self):
        result = self.decide()
        self.assertEqual((result["state"], result["nextAction"]),
                         ("DONE", "RECORD_VERIFIED_UNIT"))
        self.assertTrue(result["eligibleForVerifiedCount"])

    def test_test_free_path_requires_no_contradictory_ci(self):
        self.assertTrue(self.decide(tests_required=False, ci_head=None, ci_status=None)["verified"])
        self.assertFalse(self.decide(tests_required=False, ci_status="failure")["verified"])


class StrictCommittedRepairTests(unittest.TestCase):
    def observation(self, workflow_id, run_id, **kw):
        sha = "a" * 40
        return {"run": {"id": run_id, "workflow_id": workflow_id,
                        "head_sha": sha, "run_attempt": 1,
                        "status": "completed", "conclusion": "success"},
                "jobs": [{"id": run_id + 100, "name": "tests",
                          "run_id": run_id, "run_attempt": 1, "head_sha": sha,
                          "status": "completed", "conclusion": "success"}],
                "jobsComplete": True, **kw}

    def decide(self, **kw):
        from autopilot.scheduled_start import committed_repair_with_ci
        sha = "a" * 40
        return committed_repair_with_ci(**{
            "repository": "owner/project", "branch": "fix/one",
            "commit_sha": sha, "observed_commit": sha, "content_match": True,
            "diff_in_scope": True, "requirements": {11: ["tests"], 12: ["tests"]},
            "observations": {11: self.observation(11, 101),
                             12: self.observation(12, 102)}, **kw})

    def test_complete_workflows_allow_verified_count(self):
        result = self.decide()
        self.assertTrue(result["eligibleForVerifiedCount"])
        self.assertEqual(result["nextAction"], "RECORD_VERIFIED_UNIT")
        self.assertEqual(len(result["ciEvidence"]["workflows"]), 2)

    def test_one_green_workflow_cannot_complete_task(self):
        result = self.decide(observations={11: self.observation(11, 101)})
        self.assertFalse(result["eligibleForVerifiedCount"])
        self.assertEqual((result["state"], result["nextAction"]),
                         ("VERIFY", "OBSERVE_EXACT_CI"))

    def test_pending_ci_is_not_done(self):
        first = self.observation(11, 101)
        second = self.observation(12, 102)
        second["run"].update(status="in_progress", conclusion=None)
        result = self.decide(observations={11: first, 12: second})
        self.assertEqual(result["nextAction"], "WAIT_VERIFY")
        self.assertFalse(result["verified"])

    def test_actual_failure_keeps_verify_state(self):
        first = self.observation(11, 101)
        second = self.observation(12, 102)
        second["run"]["conclusion"] = "failure"
        second["jobs"][0]["conclusion"] = "failure"
        second["failureCause"] = "TEST_FAILURE"
        result = self.decide(observations={11: first, 12: second})
        self.assertEqual((result["state"], result["nextAction"]),
                         ("VERIFY", "DIAGNOSE_CI"))
        self.assertFalse(result["verified"])

    def test_all_green_cannot_override_unconfirmed_write_or_bad_diff(self):
        for kw, action in (({"observed_commit": None}, "RECONCILE_WRITE"),
                           ({"diff_in_scope": False}, "REVIEW_COMMITTED_DIFF"),
                           ({"content_match": False}, "REVIEW_COMMITTED_DIFF")):
            with self.subTest(kw=kw):
                result = self.decide(**kw)
                self.assertEqual(result["nextAction"], action)
                self.assertFalse(result["eligibleForVerifiedCount"])

    def test_unknown_workflow_and_incomplete_listing_never_count(self):
        for second in (self.observation(13, 102),
                       self.observation(12, 102, jobsComplete=False)):
            result = self.decide(observations={11: self.observation(11, 101),
                                               12: second})
            self.assertFalse(result["eligibleForVerifiedCount"])
            self.assertEqual(result["nextAction"], "OBSERVE_EXACT_CI")

    def test_reused_job_id_cannot_be_counted_as_another_workflow(self):
        first = self.observation(11, 101)
        second = self.observation(12, 102)
        second["jobs"][0]["id"] = first["jobs"][0]["id"]
        with self.assertRaisesRegex(ValueError, "Duplicate job"):
            self.decide(observations={11: first, 12: second})

    def test_run_change_during_paged_read_cannot_complete_repair(self):
        first = self.observation(11, 101)
        second = self.observation(12, 102)
        second["runAfter"] = dict(second["run"], run_attempt=2)
        second["jobPages"] = [{"page": 1, "total_count": 1,
                               "jobs": second.pop("jobs")}]
        second["pageSize"] = 100
        del second["jobsComplete"]
        result = self.decide(observations={11: first, 12: second})
        self.assertEqual((result["state"], result["nextAction"]),
                         ("VERIFY", "OBSERVE_EXACT_CI"))
        self.assertFalse(result["eligibleForVerifiedCount"])
        self.assertEqual(result["ciEvidence"]["workflows"][1]["reason"],
                         "RUN_CHANGED_DURING_OBSERVATION")
