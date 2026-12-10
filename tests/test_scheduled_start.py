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

    def test_verified_native_does_not_depend_on_deferred_fallback(self):
        for fallback in (
                {"fallback_version": "0.39.4"},
                {"fallback_sha": "main", "fallback_version": "unknown",
                 "fallback_attempted": True},
                {"fallback_sha": SHA}):
            with self.subTest(fallback=fallback):
                plan = self.plan(native_version="0.43.3-6.11", **fallback)
                self.assertEqual((plan["mode"], plan["nextAction"]),
                                 ("NATIVE", "READ_TARGET"))
                self.assertIsNone(plan["sourceSha"])
                self.assertEqual(self.plan(native_version="0.43.3-6.11",
                    repo_access=False, **fallback)["nextAction"], "STOP_DEPENDENT_WORK")
                pending = self.plan(native_version="0.43.3-6.11",
                    repo_access=None, target_read_authorized=True, **fallback)
                self.assertEqual(pending["nextAction"], "CHECK_TARGET_ACCESS")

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


    def test_unknown_access_requires_read_only_probe(self):
        plan = self.plan(repo_access=None, target_read_authorized=True)
        self.assertEqual((plan["mode"], plan["reason"], plan["nextAction"]),
                         ("PENDING", "ACCESS_NOT_OBSERVED", "CHECK_TARGET_ACCESS"))
        self.assertIsNone(plan["version"])
        self.assertEqual(startup_completion(plan,target_read=False,verified_units=0),
                         "INITIALIZATION_NOT_ADVANCED")

    def test_probe_never_overrides_denial_or_missing_github(self):
        for kw in ({"repo_access":False,"target_read_authorized":True},
                   {"repo_access":None,"target_read_authorized":False},
                   {"repo_access":None,"target_read_authorized":True,"github_available":False}):
            with self.subTest(kw=kw):
                self.assertEqual(self.plan(**kw)["nextAction"],"STOP_DEPENDENT_WORK")

    def test_pending_access_is_not_executable_even_if_skill_and_head_observed(self):
        plan = self.plan(repo_access=None,target_read_authorized=True,
                         native_version="0.38.0",target_read=True)
        self.assertEqual(plan["nextAction"],"CHECK_TARGET_ACCESS")
        self.assertEqual(plan["mode"],"PENDING")

    def test_probe_authorization_and_access_types_strict(self):
        for kw in ({"repo_access":1},{"repo_access":"unknown"},{"target_read_authorized":1}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.plan(**kw)


    def test_execution_first_skips_optional_fallback_for_authorized_scope(self):
        plan = self.plan(fallback_authorized=True, direct_first=True,
                         direct_authorized=True, direct_scope_complete=True)
        self.assertEqual((plan["mode"], plan["nextAction"]), ("DIRECT_GITHUB", "READ_TARGET"))
        self.assertIsNone(plan["version"])
        self.assertIsNone(plan["sourceSha"])
        self.assertEqual(startup_completion(plan,target_read=False,verified_units=0),
                         "INITIALIZATION_NOT_ADVANCED")

    def test_execution_first_keeps_verified_native_and_fallback(self):
        base = dict(direct_first=True,direct_authorized=True,direct_scope_complete=True)
        self.assertEqual(self.plan(**base,native_version="0.39.2")["mode"],"NATIVE")
        p = self.plan(**base,fallback_authorized=True,fallback_attempted=True,
                      fallback_version="0.39.2",fallback_sha=SHA)
        self.assertEqual((p["mode"],p["nextAction"]),("FALLBACK","READ_TARGET"))

    def test_execution_first_cannot_bypass_authorization_or_access(self):
        for kw in ({"direct_authorized":False},{"direct_scope_complete":False}):
            p = self.plan(**{"direct_first":True,"direct_authorized":True,
                             "direct_scope_complete":True,"fallback_authorized":True,**kw})
            self.assertEqual(p["nextAction"],"READ_FALLBACK_SOURCE")
        for kw in ({"repo_access":False},{"github_available":False}):
            p = self.plan(direct_first=True,direct_authorized=True,direct_scope_complete=True,**kw)
            self.assertEqual(p["nextAction"],"STOP_DEPENDENT_WORK")
        p = self.plan(repo_access=None,target_read_authorized=True,direct_first=True,
                      direct_authorized=True,direct_scope_complete=True)
        self.assertEqual(p["nextAction"],"CHECK_TARGET_ACCESS")

    def test_execution_first_after_target_read_and_invalid_flag(self):
        p = self.plan(direct_first=True,direct_authorized=True,direct_scope_complete=True,
                      target_read=True,fallback_authorized=True)
        self.assertEqual((p["mode"],p["nextAction"]),("DIRECT_GITHUB","EXECUTE_NEXT_TASK"))
        with self.assertRaises(ValueError): self.plan(direct_first=1)


    def test_v4_metadata_and_standard_are_not_completed_work(self):
        from autopilot.scheduled_start import execution_gate
        for stage, expected in (("metadata","READ_STANDARD"),
                                ("standard","READ_TARGET_FILE"),
                                ("target","PRODUCE_CONTENT"),
                                ("content","CHECK_CONTENT"),
                                ("checked","ATTEMPT_WRITE"),
                                ("write_attempted","RECONCILE_WRITE")):
            with self.subTest(stage=stage):
                self.assertEqual(execution_gate(stage=stage,write_authorized=True,
                    read_only=False),{"nextAction":expected,"status":"CONTINUE"})

    def test_v4_read_only_never_requests_write(self):
        from autopilot.scheduled_start import execution_gate
        self.assertEqual(execution_gate(stage="checked",write_authorized=False,
                        read_only=True)["nextAction"],"VERIFY_AUDIT_FINDINGS")
        with self.assertRaises(ValueError):
            execution_gate(stage="write_attempted",write_authorized=False,read_only=True)

    def test_v4_missing_write_authority_blocks_mutations(self):
        from autopilot.scheduled_start import execution_gate
        self.assertEqual(execution_gate(stage="checked",write_authorized=False,
                        read_only=False)["status"],"WRITE_NOT_AUTHORIZED")

    def test_v4_exhaustion_and_real_block_not_success(self):
        from autopilot.scheduled_start import execution_gate
        self.assertEqual(execution_gate(stage="standard",write_authorized=True,
                        read_only=False,within_budget=False)["status"],"NO_VERIFIED_WORK")
        self.assertEqual(execution_gate(stage="target",write_authorized=True,
                        read_only=False,dependent_blocked=True)["status"],"BLOCKED")

    def test_v4_verified_units_continue_or_finish(self):
        from autopilot.scheduled_start import execution_gate
        args=dict(stage="verified",write_authorized=True,read_only=False,verified_units=1)
        self.assertEqual(execution_gate(**args)["nextAction"],"READ_TARGET_FILE")
        self.assertEqual(execution_gate(**args,remaining_tasks=False)["status"],"WORK_VERIFIED")
        with self.assertRaises(ValueError):
            execution_gate(**{**args,"verified_units":0})

    def test_v4_strict_evidence_types(self):
        from autopilot.scheduled_start import execution_gate
        base=dict(stage="standard",write_authorized=True,read_only=False)
        for kw in ({"stage":"planned"},{"verified_units":True},{"within_budget":1},
                   {"remaining_tasks":"yes"},{"read_only":0}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                execution_gate(**{**base,**kw})

    def test_pending_or_blocked_initialization_cannot_claim_verified_work(self):
        for plan in (self.plan(repo_access=None, target_read_authorized=True),
                     self.plan(github_available=False),
                     self.plan(fallback_authorized=True)):
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                startup_completion(plan, target_read=True, verified_units=1)

    def test_inconsistent_startup_mode_cannot_claim_work(self):
        plan = self.plan(native_version="0.39.3")
        for mode in ("BLOCKED", "PENDING", "UNKNOWN", None):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                startup_completion({**plan, "mode": mode}, target_read=True, verified_units=1)

    def test_completion_requires_mode_specific_source_evidence(self):
        plans = [
            (self.plan(native_version="0.39.4"), [
                {"version": None}, {"version": "@AutoPilot"}, {"sourceSha": SHA},
                {"reason":"PINNED_SOURCE_OBSERVED"}]),
            (self.plan(fallback_authorized=True,fallback_attempted=True,
                       fallback_version="0.39.4",fallback_sha=SHA), [
                {"version":None}, {"sourceSha":None}, {"sourceSha":"main"},
                {"reason":"SKILL_OBSERVED"}]),
            (self.plan(direct_authorized=True,direct_scope_complete=True), [
                {"version":"0.39.4"}, {"sourceSha":SHA},
                {"reason":"SKILL_OBSERVED"}])
        ]
        for plan, changes in plans:
            self.assertEqual(startup_completion(plan,target_read=True,verified_units=1),
                             "WORK_VERIFIED")
            for change in changes:
                with self.subTest(plan=plan["mode"],change=change), self.assertRaises(ValueError):
                    startup_completion({**plan,**change},target_read=True,verified_units=1)

    def test_completion_rejects_contradictory_execution_observation(self):
        plan = self.plan(native_version="0.39.4",target_read=True)
        with self.assertRaises(ValueError):
            startup_completion(plan,target_read=False,verified_units=0)

    def test_pending_bootstrap_action_must_match_mode(self):
        plan = self.plan(fallback_authorized=True)
        for mode in ("NATIVE","DIRECT_GITHUB","BLOCKED"):
            with self.subTest(mode=mode),self.assertRaises(ValueError):
                startup_completion({**plan,"mode":mode},target_read=False,verified_units=0)

    def test_pending_bootstrap_stays_initialization_even_with_prior_target_read(self):
        for plan in (self.plan(repo_access=None, target_read_authorized=True,
                               target_read=True),
                     self.plan(fallback_authorized=True, target_read=True)):
            with self.subTest(plan=plan):
                self.assertEqual(startup_completion(plan, target_read=True,
                    verified_units=0), "INITIALIZATION_NOT_ADVANCED")

    def test_blocked_bootstrap_stays_blocked_with_prior_target_read(self):
        plan = self.plan(github_available=False, target_read=True)
        self.assertEqual(startup_completion(plan, target_read=True,
            verified_units=0), "BLOCKED")

    def test_pending_access_requires_matching_observed_reason(self):
        plan = self.plan(repo_access=None, target_read_authorized=True)
        for reason in (None, "NO_VERIFIED_INSTRUCTION_SOURCE", "SKILL_OBSERVED", "unknown"):
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                startup_completion({**plan, "reason": reason},
                                   target_read=False, verified_units=0)

    def test_pending_fallback_requires_exact_pinned_source_locator(self):
        plan = self.plan(fallback_authorized=True)
        for changes in ({"reason": "ACCESS_NOT_OBSERVED"},
                        {"sourceRepository": "other/repo"},
                        {"manifestPath": "other.json"},
                        {"skillPath": "untrusted/SKILL.md"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                startup_completion({**plan, **changes}, target_read=False, verified_units=0)
        self.assertEqual(startup_completion(plan, target_read=False, verified_units=0),
                         "INITIALIZATION_NOT_ADVANCED")

    def test_blocked_requires_known_bootstrap_reason(self):
        for plan in (self.plan(github_available=False), self.plan(repo_access=False),
                     self.plan()):
            self.assertEqual(startup_completion(plan, target_read=False, verified_units=0),
                             "BLOCKED")
            for reason in (None, "", "ACCESS_NOT_OBSERVED", "SKILL_OBSERVED", []):
                with self.subTest(reason=reason), self.assertRaises(ValueError):
                    startup_completion({**plan, "reason": reason},
                                       target_read=False, verified_units=0)
