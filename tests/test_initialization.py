"""Startup gate regression tests: observed capabilities, not claimed activation."""
import unittest
from autopilot.initialization import startup_plan, CORE

class InitializationTests(unittest.TestCase):
    def test_core_order_and_missing_status(self):
        plan = startup_plan({}, suggested=[])
        self.assertEqual([x["name"] for x in plan["core"]], list(CORE))
        self.assertTrue(all(x["status"] == "UNKNOWN" for x in plan["core"]))
        self.assertFalse(plan["repositoryReady"])

    def test_core_inspected_before_suggestions(self):
        plan = startup_plan({"GitHub": "AVAILABLE", "Context7": "AVAILABLE"},
                            suggested=["Context7", "QA", "QA"])
        self.assertEqual([x["name"] for x in plan["suggested"]], ["QA"])
        self.assertTrue(plan["repositoryReady"])

    def test_optional_core_does_not_block_github(self):
        plan = startup_plan({"GitHub": "AVAILABLE", "Superpowers": "UNAVAILABLE",
                             "Replit": "NOT_CONNECTED"})
        self.assertTrue(plan["repositoryReady"])

    def test_catalog_presence_not_availability(self):
        for status in ("INSTALLED", "UNKNOWN", "NOT_CONNECTED", "NOT_INSTALLED", "UNAVAILABLE"):
            with self.subTest(status=status):
                self.assertFalse(startup_plan({"GitHub": status})["repositoryReady"])

    def test_plugin_creator_only_by_request(self):
        evidence = {"GitHub": "AVAILABLE", "Plugin Creator": "AVAILABLE"}
        self.assertEqual(startup_plan(evidence, suggested=["Plugin Creator"])["suggested"], [])
        self.assertEqual(startup_plan(evidence, suggested=["Plugin Creator"],
                                     creator_requested=True)["suggested"][0]["name"], "Plugin Creator")

    def test_no_install_suggestion_for_unknown(self):
        p = startup_plan({}, suggested=["QA"])
        self.assertFalse(p["suggested"][0]["canSuggestInstall"])

    def test_install_suggestion_only_confirmed_missing(self):
        p = startup_plan({"QA": "NOT_INSTALLED"}, suggested=["QA"])
        self.assertTrue(p["suggested"][0]["canSuggestInstall"])

    def test_case_insensitive_deduplication(self):
        p = startup_plan({"github": "AVAILABLE", "QA": "AVAILABLE"},
                         suggested=["GITHUB", "qa", "QA"])
        self.assertTrue(p["repositoryReady"])
        self.assertEqual(len(p["suggested"]), 1)

    def test_conflicting_observations_rejected(self):
        with self.assertRaises(ValueError):
            startup_plan({"GitHub": "AVAILABLE", "github": "UNAVAILABLE"})

    def test_invalid_inputs_rejected(self):
        for args in ({"observed": []}, {"observed": {"QA": "FAKE"}},
                     {"observed": {}, "suggested": "QA"},
                     {"observed": {}, "creator_requested": 1}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                startup_plan(**args)

    def test_available_does_not_grant_authorization(self):
        p = startup_plan({"GitHub": "AVAILABLE", "Replit": "AVAILABLE"})
        self.assertNotIn("authorized", p)
        self.assertFalse(any("invoke" in x for x in p["core"]))

    def test_reserved_aliases_cannot_bypass_creator_gate(self):
        for name in ("plugin-creator", "Plugin_Creator", "@Plugin Creator"):
            with self.subTest(name=name):
                self.assertEqual(startup_plan({}, suggested=[name])["suggested"], [])

    def test_skill_aliases_are_not_duplicate_candidates(self):
        p = startup_plan({}, suggested=["@GitHub AutoPilot", "github_autopilot", "AutoPilot"])
        self.assertEqual(p["suggested"], [])

    def test_explicit_core_invocation_banner(self):
        plan = startup_plan({})
        self.assertEqual(plan["invocation"], "@GitHub @Superpowers @Replit @Context7")
        self.assertEqual([x["name"] for x in plan["core"]],
                         ["GitHub", "Superpowers", "Replit", "Context7"])

    def test_banner_is_not_activation_evidence(self):
        plan = startup_plan({}, suggested=["Plugin Creator", "QA"])
        self.assertFalse(plan["repositoryReady"])
        self.assertTrue(all(x["status"] == "UNKNOWN" for x in plan["core"]))
        self.assertNotIn("Plugin Creator", plan["invocation"])
        self.assertNotIn("QA", plan["invocation"])


class FastStartupTests(unittest.TestCase):
    def plan(self, observed=None, **kw):
        from autopilot.initialization import fast_startup_plan
        return fast_startup_plan({"GitHub":"AVAILABLE"} if observed is None else observed,
            **{"scope_authorized":True,"repo_access":True,"target_read":True,**kw})

    def test_only_github_required_for_independent_repo_work(self):
        p = self.plan()
        self.assertEqual(p["nextAction"],"EXECUTE_NEXT_TASK")
        self.assertEqual(p["requiredNames"],["GitHub"])
        self.assertEqual(p["deferredNames"],["Superpowers","Replit","Context7"])
        self.assertTrue(p["canProceed"])

    def test_optional_failure_not_a_startup_blocker(self):
        p = self.plan({"GitHub":"AVAILABLE","Superpowers":"UNAVAILABLE","Replit":"NOT_CONNECTED"})
        self.assertTrue(p["canProceed"])

    def test_deferred_status_conflicts_do_not_block_independent_startup(self):
        for observed in (
            {"GitHub": "AVAILABLE", "Replit": "AVAILABLE", "@Replit": "UNAVAILABLE"},
            {"GitHub": "AVAILABLE", "Replit": "INVALID"},
        ):
            with self.subTest(observed=observed):
                result = self.plan(observed)
                self.assertEqual(result["nextAction"], "EXECUTE_NEXT_TASK")
                self.assertEqual(result["requiredNames"], ["GitHub"])
                self.assertIn("Replit", result["deferredNames"])
                with self.assertRaises(ValueError):
                    self.plan(observed, required=["Replit"])
                with self.assertRaises(ValueError):
                    startup_plan(observed)

    def test_target_read_before_optional_discovery(self):
        p = self.plan(required=["Context7"],target_read=False)
        self.assertEqual((p["nextAction"],p["integration"]),("READ_TARGET","GitHub"))
        p = self.plan(required=["Context7"])
        self.assertEqual((p["nextAction"],p["integration"]),("DISCOVER_REQUIRED","Context7"))

    def test_one_actual_discovery_attempt_then_block_only_dependent_task(self):
        p = self.plan(required=["Context7"],attempted=["@context7"])
        self.assertEqual(p["nextAction"],"BLOCKED_REQUIRED")
        self.assertTrue(self.plan(attempted=["Context7"])["canProceed"])

    def test_scope_and_access_are_not_inferred(self):
        self.assertEqual(self.plan(scope_authorized=False)["nextAction"],"REVIEW_AUTHORIZATION")
        self.assertEqual(self.plan(repo_access=None,target_read=False)["nextAction"],"CHECK_TARGET_ACCESS")
        self.assertEqual(self.plan(repo_access=False,target_read=False)["nextAction"],"STOP_DEPENDENT_WORK")
        with self.assertRaises(ValueError):
            self.plan(repo_access=False)

    def test_github_discovery_first_and_manual_connection(self):
        p = self.plan({},required=["Context7"],repo_access=None,target_read=False)
        self.assertEqual((p["nextAction"],p["integration"]),("DISCOVER_REQUIRED","GitHub"))
        p = self.plan({"GitHub":"NOT_CONNECTED"},repo_access=None,target_read=False)
        self.assertEqual(p["nextAction"],"REVIEW_CONNECTION")

    def test_plugin_creator_is_never_implicitly_authorized(self):
        with self.assertRaises(PermissionError):
            self.plan(required=["Plugin Creator"])
        p = self.plan(required=["Plugin Creator"],creator_requested=True)
        self.assertEqual(p["integration"],"Plugin Creator")

    def test_required_aliases_deduplicated_and_ordered(self):
        p = self.plan(required=["@Context7","context7","Replit"])
        self.assertEqual(p["requiredNames"],["GitHub","Replit","Context7"])
        self.assertEqual(p["integration"],"Replit")
