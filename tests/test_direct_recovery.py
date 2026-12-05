import unittest
from autopilot.scheduled_start import direct_recovery_plan


class DirectRecoveryTests(unittest.TestCase):
    def plan(self, **kw):
        return direct_recovery_plan(**{"stage":"TARGET_READ","attempts":1,
            "failure":"TRANSIENT","github_available":True,"repo_access":True,
            "direct_authorized":True,"direct_scope_complete":True,
            "within_budget":True,**kw})

    def test_read_retry_uses_same_attempts(self):
        r = self.plan()
        self.assertEqual((r["action"],r["mode"],r["nextAttempt"]),
                         ("DIRECT_GITHUB_RETRY","DIRECT_GITHUB",2))
        self.assertTrue(r["sameOperationRequired"])

    def test_unknown_and_present_write_never_repeat(self):
        for effect, action in (("UNKNOWN","RECONCILE_WRITE"),("PRESENT","VERIFY_EXISTING")):
            r = self.plan(stage="WRITE",effect=effect,attempts=3)
            self.assertEqual(r["action"],action)
            self.assertIsNone(r["nextAttempt"])

    def test_reconciled_absent_write_requires_fresh_head(self):
        self.assertEqual(self.plan(stage="WRITE",effect="ABSENT")["action"],"REPLAN_WRITE")
        self.assertEqual(self.plan(stage="WRITE",effect="ABSENT",head_fresh=True)["action"],
                         "DIRECT_GITHUB_RETRY")

    def test_limits_and_scope(self):
        for kw, action in (({"attempts":3},"CHANGE_STRATEGY"),
                           ({"within_budget":False},"TIME_END"),
                           ({"direct_scope_complete":False},"REVIEW_AUTHORIZATION"),
                           ({"direct_authorized":False},"REVIEW_AUTHORIZATION"),
                           ({"repo_access":None},"CHECK_TARGET_ACCESS"),
                           ({"repo_access":False},"REVIEW_AUTHORIZATION"),
                           ({"github_available":False},"DEPENDENT_GITHUB_UNAVAILABLE"),
                           ({"failure":"ACCESS_DENIED"},"BLOCKED"),
                           ({"stage":"GENERATE"},"REVIEW_EXECUTOR")):
            with self.subTest(kw=kw):
                self.assertEqual(self.plan(**kw)["action"],action)

    def test_rate_limit_blocks_even_reconciliation(self):
        r = self.plan(stage="WRITE",failure="RATE_LIMIT",retry_after_seconds=60)
        self.assertEqual(r["action"],"WAIT_RETRY_AFTER")
        self.assertTrue(r["reconcileRequired"])
        self.assertEqual(r["delaySeconds"],60)


    def test_blocked_advisory_does_not_expose_execution_attempt(self):
        for kw in ({"direct_scope_complete":False},{"repo_access":None},
                   {"github_available":False},{"stage":"GENERATE"}):
            with self.subTest(kw=kw):
                self.assertIsNone(self.plan(**kw)["nextAttempt"])

    def test_generator_inspection_never_routes_to_repository_transport(self):
        for failure in ("UNKNOWN","CONFLICT","AMBIGUOUS","TRANSIENT"):
            with self.subTest(failure=failure):
                r=self.plan(stage="GENERATE",failure=failure)
                self.assertEqual(r["action"],"REVIEW_EXECUTOR")
                self.assertEqual(r["mode"],"BLOCKED")
                self.assertIsNone(r["nextAttempt"])
        self.assertEqual(self.plan(stage="GENERATE",failure="ACCESS_DENIED")["action"],
                         "BLOCKED")
        self.assertEqual(self.plan(stage="GENERATE",within_budget=False)["action"],
                         "TIME_END")
