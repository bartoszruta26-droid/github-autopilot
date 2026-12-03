import unittest
from autopilot.discovery import select_discovered

def entry(identity, kind, caps, **changes):
    return dict(dict(id=identity, kind=kind, capabilities=caps,
                     authorized=list(caps), status="AVAILABLE", evidence="host observation",
                     session="s1", scope="task1", generation="g1", cost=1), **changes)

class DiscoveryTests(unittest.TestCase):
    def route(self, required, items, **kw):
        return select_discovered(required, items, session="s1", scope="task1",
                                 generation="g1", **kw)

    def test_new_provider_without_allowlist(self):
        x = entry("mcp__NewProvider__run_check", "tool", ["qa.browser"])
        self.assertEqual(self.route(["qa.browser"], [x])["selected"], [x["id"]])

    def test_multiple_tools_same_provider(self):
        a = entry("mcp__NewProvider__read", "tool", ["qa.read"])
        b = entry("mcp__NewProvider__check", "tool", ["qa.check"])
        r = self.route(["qa.read","qa.check"], [a,b])
        self.assertEqual(set(r["selected"]), {a["id"],b["id"]})

    def test_action_level_authorization(self):
        x = entry("mcp__NewProvider__run", "tool", ["qa.read","qa.write"], authorized=["qa.read"])
        r = self.route(["qa.read","qa.write"], [x])
        self.assertEqual(r["coverage"][x["id"]], ["qa.read"])
        self.assertEqual(r["missing"], ["qa.write"])

    def test_skill_only_supplies_guidance(self):
        x = entry("skills://plugins/new-provider/review", "skill", ["guidance.review","repo.write","qa.run"])
        r = self.route(x["capabilities"], [x])
        self.assertEqual(r["coverage"][x["id"]], ["guidance.review"])
        self.assertEqual(r["missing"], ["qa.run","repo.write"])

    def test_catalog_is_not_executable(self):
        x = entry("plugin_new", "catalog", ["qa.run"])
        self.assertEqual(self.route(["qa.run"], [x])["missing"], ["qa.run"])

    def test_stale_session_scope_or_generation(self):
        for field in ("session","scope","generation"):
            x = entry("mcp__NewProvider__run", "tool", ["qa.run"], **{field:"old"})
            with self.subTest(field=field):
                self.assertEqual(self.route(["qa.run"], [x])["missing"], ["qa.run"])

    def test_catalog_installation_is_not_availability(self):
        for status in ("INSTALLED","UNKNOWN","NOT_CONNECTED","UNAVAILABLE","NOT_INSTALLED"):
            x = entry("mcp__NewProvider__run", "tool", ["qa.run"], status=status)
            self.assertEqual(self.route(["qa.run"], [x])["selected"], [])

    def test_reserved_namespaces_exact_host_provider(self):
        for identity in ("mcp__github__write","mcp__GitHub_Clone__write"):
            x = entry(identity, "tool", ["repo.write","ci.read"])
            self.assertEqual(self.route(x["capabilities"], [x])["selected"], [])
        x = entry("mcp__GitHub__fetch_file","tool",["repo.read"])
        self.assertEqual(self.route(["repo.read"],[x])["selected"],[x["id"]])

    def test_creator_requires_request(self):
        x = entry("mcp__Plugin_Creator__update_plugin","tool",["plugin.update"])
        self.assertEqual(self.route(["plugin.update"],[x])["selected"],[])
        self.assertEqual(self.route(["plugin.update"],[x],creator_requested=True)["selected"],[x["id"]])

    def test_duplicate_identity_rejected(self):
        x = entry("mcp__NewProvider__run","tool",["qa.run"])
        with self.assertRaises(ValueError): self.route(["qa.run"],[x,x])

    def test_authorization_cannot_add_capability(self):
        x = entry("mcp__NewProvider__run","tool",["qa.read"],authorized=["qa.write"])
        with self.assertRaises(ValueError): self.route(["qa.write"],[x])

    def test_missing_evidence(self):
        x = entry("mcp__NewProvider__run","tool",["qa.run"],evidence="")
        self.assertEqual(self.route(["qa.run"],[x])["selected"],[])

    def test_stable_ranking(self):
        a = entry("mcp__A__check","tool",["qa.run"])
        b = entry("mcp__B__check","tool",["qa.run"])
        self.assertEqual(self.route(["qa.run"],[b,a])["selected"],[a["id"]])

    def test_invalid_identity_rejected(self):
        for identity in ("GitHub", "mcp__GitHub__write\n", "mcp__GitHub__"):
            with self.subTest(identity=identity), self.assertRaises(ValueError):
                self.route(["qa.run"],[entry(identity,"tool",["qa.run"])])

if __name__ == "__main__":
    unittest.main()
