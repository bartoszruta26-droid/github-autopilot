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
        result = self.decide(stage="verified", verified_units=1, remaining_tasks=False)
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
        self.assertTrue(self.decide(within_budget=False)["reportAllowed"])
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
