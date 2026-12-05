"""Retry policy regression tests; no external services or sleeps."""
import unittest
from autopilot import scheduled_start


class OperationRetryTests(unittest.TestCase):
    def decide(self, **kw):
        planner = getattr(scheduled_start, "operation_retry", None)
        self.assertTrue(callable(planner), "Missing operation retry planner")
        return planner(**{"stage": "TARGET_READ", "attempts": 1,
                          "failure": "TRANSIENT", "authorized": True, **kw})

    def test_transient_read_retry_second_and_third(self):
        for attempts in (1, 2):
            with self.subTest(attempts=attempts):
                result = self.decide(attempts=attempts)
                self.assertEqual((result["action"], result["nextAttempt"]),
                                 ("RETRY", attempts + 1))

    def test_generation_failure_retries_without_external_write(self):
        self.assertEqual(self.decide(stage="GENERATE", attempts=2)["action"], "RETRY")

    def test_source_read_retry_distinct_from_plugin_activation(self):
        self.assertEqual(self.decide(stage="INITIALIZATION_READ")["action"], "RETRY")

    def test_third_failure_ends_retries(self):
        self.assertEqual(self.decide(attempts=3)["action"], "CHANGE_STRATEGY")
        self.assertIsNone(self.decide(attempts=4)["nextAttempt"])

    def test_ambiguous_write_never_replayed_without_readback(self):
        for failure in ("TRANSIENT", "AMBIGUOUS", "UNKNOWN"):
            with self.subTest(failure=failure):
                self.assertEqual(self.decide(stage="WRITE", failure=failure)["action"],
                                 "RECONCILE_WRITE")

    def test_existing_write_verified_even_after_third_attempt(self):
        result = self.decide(stage="WRITE", attempts=3, failure="AMBIGUOUS", effect="PRESENT")
        self.assertEqual(result["action"], "VERIFY_EXISTING")
        self.assertIsNone(result["nextAttempt"])

    def test_absence_without_fresh_head_is_not_permission_to_retry(self):
        self.assertEqual(self.decide(stage="WRITE", effect="ABSENT")["action"],
                         "REPLAN_WRITE")

    def test_confirmed_absence_and_fresh_head_allow_retry(self):
        self.assertEqual(self.decide(stage="WRITE", effect="ABSENT",
                                    head_fresh=True)["nextAttempt"], 2)

    def test_conflict_requires_replan_even_with_fresh_head(self):
        self.assertEqual(self.decide(stage="WRITE", failure="CONFLICT",
                                    effect="ABSENT", head_fresh=True)["action"], "REPLAN_WRITE")

    def test_denial_and_confirmation_never_trigger_retry(self):
        self.assertEqual(self.decide(failure="ACCESS_DENIED")["action"], "BLOCKED")
        self.assertEqual(self.decide(failure="CONFIRMATION_REQUIRED")["action"],
                         "AWAIT_CONFIRMATION")
        self.assertEqual(self.decide(authorized=False)["action"], "BLOCKED")

    def test_expired_budget_preserves_unresolved_write(self):
        result = self.decide(stage="WRITE", failure="AMBIGUOUS", within_budget=False)
        self.assertEqual(result["action"], "TIME_END")
        self.assertTrue(result["reconcileRequired"])
        self.assertIsNone(result["nextAttempt"])

    def test_rate_limit_requires_observed_retry_after(self):
        self.assertEqual(self.decide(failure="RATE_LIMIT")["action"], "OBSERVE_RETRY_AFTER")
        result = self.decide(failure="RATE_LIMIT", retry_after_seconds=30)
        self.assertEqual((result["action"], result["delaySeconds"], result["nextAttempt"]),
                         ("WAIT_RETRY_AFTER", 30, None))
        self.assertEqual(self.decide(failure="RATE_LIMIT", retry_after_seconds=0)["action"], "RETRY")

    def test_unknown_and_invalid_failure_not_blindly_retried(self):
        self.assertEqual(self.decide(failure="UNKNOWN")["action"], "INSPECT")
        self.assertEqual(self.decide(failure="INVALID_INPUT")["action"], "REVIEW_INPUT")

    def test_explicit_types_and_stage_specific_observations(self):
        for kw in ({"attempts": True}, {"attempts": 0}, {"within_budget": 1},
                   {"effect": "PRESENT"}, {"head_fresh": True},
                   {"retry_after_seconds": 2}, {"failure": "FICTION"},
                   {"failure": "RATE_LIMIT", "retry_after_seconds": -1}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.decide(**kw)

    def test_rate_limit_precedes_remote_write_reconciliation(self):
        for effect in ("UNKNOWN", "PRESENT", "ABSENT"):
            with self.subTest(effect=effect):
                args = dict(stage="WRITE", failure="RATE_LIMIT", effect=effect)
                self.assertEqual(self.decide(**args)["action"], "OBSERVE_RETRY_AFTER")
                self.assertEqual(self.decide(**args, retry_after_seconds=30)["action"],
                                 "WAIT_RETRY_AFTER")
        self.assertEqual(self.decide(stage="WRITE", failure="RATE_LIMIT",
                                    retry_after_seconds=0)["action"], "RECONCILE_WRITE")
        self.assertEqual(self.decide(stage="WRITE", failure="RATE_LIMIT",
                                    effect="PRESENT", retry_after_seconds=0)["action"],
                         "VERIFY_EXISTING")

    def test_third_rate_limited_read_does_not_schedule_a_fourth_attempt(self):
        self.assertEqual(self.decide(attempts=3, failure="RATE_LIMIT",
                                    retry_after_seconds=30)["action"], "CHANGE_STRATEGY")

    def test_invalid_input_does_not_discard_unknown_write_effect(self):
        for attempts in (1, 2, 3):
            with self.subTest(attempts=attempts):
                result = self.decide(stage="WRITE", failure="INVALID_INPUT",
                                     attempts=attempts)
                self.assertEqual(result["action"], "RECONCILE_WRITE")
                self.assertTrue(result["reconcileRequired"])
                self.assertIsNone(result["nextAttempt"])

    def test_invalid_write_input_with_observed_effect(self):
        absent = self.decide(stage="WRITE", failure="INVALID_INPUT", effect="ABSENT")
        self.assertEqual(absent["action"], "REVIEW_INPUT")
        self.assertFalse(absent["reconcileRequired"])
        present = self.decide(stage="WRITE", failure="INVALID_INPUT", effect="PRESENT")
        self.assertEqual(present["action"], "VERIFY_EXISTING")

    def test_exhausted_absent_write_cannot_replan_another_attempt(self):
        for attempts in (3, 4):
            for failure in ("CONFLICT", "TRANSIENT", "AMBIGUOUS", "UNKNOWN"):
                for fresh in (False, True):
                    with self.subTest(attempts=attempts, failure=failure, fresh=fresh):
                        result = self.decide(stage="WRITE", attempts=attempts,
                            failure=failure, effect="ABSENT", head_fresh=fresh)
                        self.assertEqual(result["action"], "CHANGE_STRATEGY")
                        self.assertIsNone(result["nextAttempt"])
                        self.assertFalse(result["reconcileRequired"])

    def test_absent_write_before_limit_still_replans_conflict_or_stale_head(self):
        for attempts in (1, 2):
            for failure, fresh in (("CONFLICT", True), ("TRANSIENT", False)):
                with self.subTest(attempts=attempts, failure=failure, fresh=fresh):
                    result = self.decide(stage="WRITE", attempts=attempts,
                        failure=failure, effect="ABSENT", head_fresh=fresh)
                    self.assertEqual(result["action"], "REPLAN_WRITE")
                    self.assertIsNone(result["nextAttempt"])

    def test_exhaustion_does_not_discard_observed_or_uncertain_effect(self):
        for effect, action in (("UNKNOWN", "RECONCILE_WRITE"),
                               ("PRESENT", "VERIFY_EXISTING")):
            with self.subTest(effect=effect):
                result = self.decide(stage="WRITE", attempts=3,
                    failure="CONFLICT", effect=effect)
                self.assertEqual(result["action"], action)
                self.assertIsNone(result["nextAttempt"])

    def test_exhausted_invalid_input_remains_review_not_retry(self):
        result = self.decide(stage="WRITE", attempts=3,
                             failure="INVALID_INPUT", effect="ABSENT")
        self.assertEqual(result["action"], "REVIEW_INPUT")
        self.assertIsNone(result["nextAttempt"])

    def test_retry_after_must_fit_observed_remaining_budget(self):
        for remaining in (1,30):
            with self.subTest(remaining=remaining):
                result=self.decide(failure="RATE_LIMIT",retry_after_seconds=30,
                                   remaining_seconds=remaining)
                self.assertEqual(result["action"],"PRESERVE_AND_RESUME")
                self.assertEqual(result["delaySeconds"],30)
                self.assertIsNone(result["nextAttempt"])
        self.assertEqual(self.decide(failure="RATE_LIMIT",retry_after_seconds=30,
                                     remaining_seconds=31)["action"],"WAIT_RETRY_AFTER")

    def test_retry_budget_preserves_unknown_effect_and_denial_precedence(self):
        for effect in ("UNKNOWN","PRESENT"):
            result=self.decide(stage="WRITE",failure="RATE_LIMIT",effect=effect,
                               attempts=3,retry_after_seconds=60,remaining_seconds=10)
            self.assertEqual(result["action"],"PRESERVE_AND_RESUME")
            self.assertTrue(result["reconcileRequired"])
            self.assertIsNone(result["nextAttempt"])
        self.assertEqual(self.decide(remaining_seconds=0)["action"],"TIME_END")
        self.assertEqual(self.decide(remaining_seconds=0,authorized=False)["action"],"BLOCKED")
        for value in (True,-1,1.5,86401):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.decide(remaining_seconds=value)
