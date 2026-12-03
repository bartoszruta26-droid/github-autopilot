"""Regression cases for actual scheduled-session initialization failures."""
import unittest
from autopilot.scheduled_start import scheduled_start_plan, startup_completion

SHA = "a"*40

class ScheduledStartTests(unittest.TestCase):
    def plan(self, **kw):
        return scheduled_start_plan(**{"github_available":True,"repo_access":True,**kw})

    def test_native_reads_target_without_optional_plugin_checks(self):
        plan=self.plan(native_version="0.38.0")
        self.assertEqual((plan["mode"],plan["nextAction"]),("NATIVE","READ_TARGET"))

    def test_empty_registry_immediately_selects_source_read(self):
        plan=self.plan(fallback_authorized=True)
        self.assertEqual(plan["nextAction"],"READ_FALLBACK_SOURCE")
        self.assertEqual(plan["sourceRepository"],"bartoszruta26-droid/github-autopilot")
        self.assertEqual(plan["skillPath"],"chatgpt-plugin/skills/github-batch-operator/SKILL.md")

    def test_verified_fallback_proceeds_to_actual_target(self):
        plan=self.plan(fallback_authorized=True,fallback_attempted=True,
                       fallback_version="0.38.0",fallback_sha=SHA)
        self.assertEqual((plan["mode"],plan["nextAction"]),("FALLBACK","READ_TARGET"))
        self.assertEqual(plan["sourceSha"],SHA)

    def test_fallback_failure_allows_explicit_independent_scope(self):
        plan=self.plan(fallback_authorized=True,fallback_attempted=True,
                       direct_authorized=True,direct_scope_complete=True)
        self.assertEqual((plan["mode"],plan["nextAction"]),("DIRECT_GITHUB","READ_TARGET"))
        self.assertIsNone(plan["version"])
        self.assertIsNone(plan["sourceSha"])

    def test_direct_mode_cannot_replace_missing_authorization(self):
        for kw in ({"direct_authorized":True},{"direct_scope_complete":True},
                   {"direct_authorized":True,"direct_scope_complete":True,"repo_access":False},
                   {"native_version":"0.38.0","github_available":False}):
            with self.subTest(kw=kw):
                self.assertEqual(self.plan(**kw)["nextAction"],"STOP_DEPENDENT_WORK")

    def test_fallback_is_not_skipped_when_available(self):
        plan=self.plan(fallback_authorized=True,direct_authorized=True,direct_scope_complete=True)
        self.assertEqual(plan["nextAction"],"READ_FALLBACK_SOURCE")

    def test_read_target_transitions_to_execution(self):
        plan=self.plan(native_version="0.38.0",target_read=True)
        self.assertEqual(plan["nextAction"],"EXECUTE_NEXT_TASK")

    def test_no_work_report_after_fallback_read_is_not_github_failure(self):
        plan=self.plan(fallback_authorized=True,fallback_attempted=True,
                       fallback_version="0.38.0",fallback_sha=SHA)
        self.assertEqual(startup_completion(plan,target_read=False,verified_units=0),
                         "INITIALIZATION_NOT_ADVANCED")
        self.assertEqual(startup_completion(plan,target_read=True,verified_units=0),
                         "NO_VERIFIED_WORK")
        self.assertEqual(startup_completion(plan,target_read=True,verified_units=1),"WORK_VERIFIED")

    def test_unavailable_access_is_distinct(self):
        plan=self.plan(github_available=False)
        self.assertEqual(startup_completion(plan,target_read=False,verified_units=0),"BLOCKED")

    def test_invalid_claims_rejected(self):
        for kw in ({"fallback_version":"0.38.0"},{"fallback_sha":SHA},
                   {"direct_authorized":1},{"repo_access":"yes"}):
            with self.subTest(kw=kw),self.assertRaises(ValueError): self.plan(**kw)
        with self.assertRaises(ValueError):
            startup_completion(self.plan(native_version="0.38.0"),target_read=False,verified_units=1)
