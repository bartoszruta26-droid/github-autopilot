"""Recovery is a fresh discovery request, never evidence of activation."""
import unittest
from autopilot.initialization import retry_plan

CORE = {"GitHub":"AVAILABLE","Superpowers":"AVAILABLE","Replit":"AVAILABLE","Context7":"AVAILABLE"}

class IntegrationRetryTests(unittest.TestCase):
    def plan(self, updates=None, **kw):
        return retry_plan({**CORE, **(updates or {})}, **kw)

    def test_available_core_no_retry(self):
        p=self.plan()
        self.assertEqual(p["retryInvocation"], "")
        self.assertEqual(p["retryNames"], [])
        self.assertTrue(p["coreAvailable"])

    def test_retry_missing_core_in_order(self):
        p=self.plan({"Superpowers":"UNKNOWN","Replit":"INSTALLED","Context7":"UNAVAILABLE"})
        self.assertEqual(p["retryInvocation"],"@Superpowers @Replit @Context7")
        self.assertFalse(p["coreAvailable"])
        self.assertEqual(p["retryNames"],["Superpowers","Replit","Context7"])

    def test_single_retry_per_integration_with_alias(self):
        p=self.plan({"Context7":"UNAVAILABLE"},attempted=["@context7"])
        self.assertEqual(p["retryNames"],[])
        self.assertEqual(p["unresolved"],["Context7"])

    def test_fresh_available_observation_resolves_retry(self):
        p=self.plan(attempted=["Context7"])
        self.assertTrue(p["coreAvailable"])
        self.assertEqual(p["unresolved"],[])

    def test_install_and_connection_require_user(self):
        p=self.plan({"Replit":"NOT_INSTALLED","Context7":"NOT_CONNECTED"})
        self.assertEqual(p["retryNames"],[])
        self.assertEqual(p["manualActions"],[
            {"name":"Replit","action":"INSTALL"},
            {"name":"Context7","action":"CONNECT"}])

    def test_missing_github_not_ready(self):
        p=self.plan({"GitHub":"UNKNOWN"})
        self.assertFalse(p["repositoryReady"])
        self.assertEqual(p["retryInvocation"],"@GitHub")

    def test_required_extra_only(self):
        p=self.plan({"QA":"UNAVAILABLE"},required_suggested=["QA","qa","@GitHub"])
        self.assertEqual(p["retryNames"],["QA"])

    def test_creator_requires_explicit_request(self):
        p=self.plan({"Plugin Creator":"UNAVAILABLE"},required_suggested=["Plugin Creator"])
        self.assertNotIn("Plugin Creator",p["retryNames"])
        p=self.plan({"Plugin Creator":"UNAVAILABLE"},required_suggested=["Plugin Creator"],creator_requested=True)
        self.assertEqual(p["retryInvocation"],"@Plugin Creator")

    def test_invalid_attempts_rejected(self):
        for attempted in ("Context7",[""],[None]):
            with self.subTest(attempted=attempted),self.assertRaises(ValueError):
                self.plan(attempted=attempted)

    def test_no_authority_inferred(self):
        p=self.plan({"GitHub":"UNAVAILABLE"})
        self.assertNotIn("authorized",p)
        self.assertFalse(p["coreAvailable"])
        self.assertFalse(p["repositoryReady"])
