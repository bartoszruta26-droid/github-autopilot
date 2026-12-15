"""Capability routing must be grounded in current observations and permissions."""
import unittest
from autopilot.registry import select_capabilities

def candidate(name, capabilities, *, status="AVAILABLE", evidence="observed tool",
              authorized=True, cost=1, session="s1"):
    return dict(name=name, capabilities=capabilities, status=status,
                evidence=evidence, authorized=authorized, cost=cost, session=session)

class RegistryTests(unittest.TestCase):
    def route(self, required, items, **kwargs):
        return select_capabilities(required, items, session="s1", **kwargs)

    def test_select_provider_covering_more_needs(self):
        items = [candidate("A", ["review"]), candidate("B", ["review", "test"])]
        self.assertEqual(self.route(["review", "test"], items)["selected"], ["B"])

    def test_unavailable_or_unauthorized_cannot_cover_need(self):
        items = [candidate("A", ["review"], status="INSTALLED"),
                 candidate("B", ["review"], authorized=False),
                 candidate("C", ["review"], evidence="")]
        self.assertEqual(self.route(["review"], items)["missing"], ["review"])

    def test_stale_session_not_reused(self):
        self.assertEqual(self.route(["review"], [candidate("A", ["review"], session="s0")])["missing"], ["review"])

    def test_stable_cost_then_name_order(self):
        items = [candidate("Z", ["test"], cost=2), candidate("B", ["test"]), candidate("A", ["test"])]
        self.assertEqual(self.route(["test"], items)["selected"], ["A"])
        self.assertEqual(self.route(["test"], list(reversed(items)))["selected"], ["A"])

    def test_repository_write_only_github(self):
        self.assertEqual(self.route(["repo.write"], [candidate("Other", ["repo.write"])])["missing"], ["repo.write"])
        self.assertEqual(self.route(["repo.write"], [candidate("@GitHub", ["repo.write"])])["selected"], ["@GitHub"])

    def test_creator_requires_explicit_request(self):
        items = [candidate("Plugin_Creator", ["plugin.update"])]
        self.assertEqual(self.route(["plugin.update"], items)["missing"], ["plugin.update"])
        self.assertEqual(self.route(["plugin.update"], items, creator_requested=True)["selected"], ["Plugin_Creator"])

    def test_duplicate_alias_rejected(self):
        with self.assertRaises(ValueError):
            self.route(["test"], [candidate("GitHub", ["test"]), candidate("@github", ["test"])])

    def test_invalid_input_rejected(self):
        for item in (candidate("A", ["test"], cost=-1),
                     candidate("A", ["test"], authorized=1),
                     candidate("A", "test"), candidate("A", ["test"], status="FAKE")):
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.route(["test"], [item])

    def test_partial_coverage_and_no_duplicate_provider(self):
        p = self.route(["test", "review", "deploy"], [candidate("A", ["test", "review"])])
        self.assertEqual(p["selected"], ["A"])
        self.assertEqual(p["missing"], ["deploy"])

    def test_empty_needs_no_selection(self):
        self.assertEqual(self.route([], [candidate("A", ["test"])])["selected"], [])

    def test_all_reserved_namespaces_require_designated_provider(self):
        for capability in ("repo", "repo.read", "repo.write.tree", "ci", "ci.read", "ci.retry"):
            with self.subTest(capability=capability):
                self.assertEqual(self.route([capability], [candidate("Other", [capability])])["missing"], [capability])
                self.assertEqual(self.route([capability], [candidate("GitHub", [capability])])["selected"], ["GitHub"])
        for capability in ("plugin", "plugin.read", "plugin.publish", "plugin.update"):
            with self.subTest(capability=capability):
                self.assertEqual(self.route([capability], [candidate("GitHub", [capability])], creator_requested=True)["missing"], [capability])
                self.assertEqual(self.route([capability], [candidate("Plugin Creator", [capability])], creator_requested=True)["selected"], ["Plugin Creator"])

    def test_unrelated_claims_do_not_inflate_integration_coverage(self):
        items = [
            candidate("Context7", ["docs.read", "repo.read", "ci.read", "plugin.update"], cost=0),
            candidate("Replit", ["test.fixture", "repo.read"], cost=1),
            candidate("GitHub", ["repo.read", "ci.read"], cost=2),
            candidate("Plugin Creator", ["plugin.update"], status="INSTALLED", cost=0),
        ]
        needs = ["repo.read", "ci.read", "docs.read", "test.fixture", "plugin.update"]
        result = self.route(needs, items, creator_requested=True)
        self.assertEqual(result, self.route(needs[::-1], items[::-1], creator_requested=True))
        self.assertEqual(result["selected"], ["GitHub", "Context7", "Replit"])
        self.assertEqual(result["coverage"], {
            "GitHub": ["ci.read", "repo.read"],
            "Context7": ["docs.read"],
            "Replit": ["test.fixture"],
        })
        self.assertEqual(result["missing"], ["plugin.update"])
        self.assertEqual(result["excluded"], [{"name": "Plugin Creator", "reason": "INSTALLED"}])

    def test_noncanonical_capability_names_rejected(self):
        for capability in ("Repo.write", "repo..write", "repo/write", "repo.write\n", "repo. write"):
            with self.subTest(capability=capability):
                with self.assertRaises(ValueError):
                    self.route([capability], [])
                with self.assertRaises(ValueError):
                    self.route(["test"], [candidate("Other", [capability])])

    def test_control_characters_in_provider_name_rejected(self):
        with self.assertRaises(ValueError):
            self.route(["repo.read"], [candidate("GitHub\n", ["repo.read"])])
