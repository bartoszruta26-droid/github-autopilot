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
