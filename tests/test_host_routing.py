"""Routing preferences do not infer host identity, permission or quota."""
import unittest
from autopilot.host_routing import route_operation

def route(**kw):
    return route_operation(**{"host":"CHAT","host_observed":True,"operation":"repo.write",
        "authorized":True,"direct_available":True,"direct_sufficient":True,
        "work_available":True,"work_authorized":False,"direct_provider":"GitHub",**kw})

class HostRoutingTests(unittest.TestCase):
    def test_work_uses_the_same_direct_authorization_gates(self):
        self.assertEqual(route(host="WORK")["action"], "DIRECT")
        for host in ("CHAT", "WORK"):
            for missing in (dict(authorized=False), dict(direct_available=False),
                            dict(direct_sufficient=False), dict(direct_provider="Other")):
                with self.subTest(host=host, missing=missing):
                    self.assertEqual(route(host=host, **missing)["action"], "BLOCKED")
    def test_chat_prefers_direct(self):
        self.assertEqual(route(host="CHAT")["action"],"DIRECT")
    def test_no_assumed_host(self):
        self.assertEqual(route(host_observed=False)["host"],"UNKNOWN")
    def test_unknown_host_direct(self):
        self.assertEqual(route(host="UNKNOWN")["action"],"DIRECT")
    def test_no_authority(self):
        self.assertEqual(route(authorized=False)["action"],"BLOCKED")
    def test_no_alternate_repo_writer(self):
        self.assertEqual(route(direct_provider="Replit")["action"],"BLOCKED")
    def test_repo_write_cannot_fallback_to_work(self):
        self.assertEqual(route(direct_available=False,work_authorized=True)["action"],"BLOCKED")
    def test_repo_read_cannot_fallback_to_work(self):
        self.assertEqual(route(operation="repo.read",direct_sufficient=False,work_authorized=True)["action"],"BLOCKED")
    def test_plugin_update_requires_creator(self):
        self.assertEqual(route(operation="plugin.update")["action"],"BLOCKED")
        self.assertEqual(route(operation="plugin.update",direct_provider="Plugin Creator")["action"],"DIRECT")
    def test_work_for_required_nonrepo_operation_is_blocked(self):
        self.assertEqual(route(host="WORK",operation="ui.test",direct_sufficient=False,work_authorized=True)["action"],"BLOCKED")
    def test_work_must_be_authorized(self):
        self.assertEqual(route(operation="ui.test",direct_sufficient=False)["action"],"BLOCKED")
    def test_chat_does_not_start_work(self):
        self.assertEqual(route(host="CHAT",operation="ui.test",direct_available=False,work_authorized=True)["action"],"BLOCKED")
    def test_unknown_host_never_assumes_work(self):
        self.assertEqual(route(host_observed=False,operation="ui.test",direct_available=False,work_authorized=True)["action"],"BLOCKED")
    def test_no_quota_claim(self):
        self.assertIsNone(route()["quotaSavings"])
    def test_invalid_inputs(self):
        for kw in ({"host":"AUTO"},{"authorized":1},{"operation":""},{"direct_available":1}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                route(**kw)

    def test_reserved_bare_namespace_requires_provider(self):
        for operation in ("repo", "ci", "plugin"):
            with self.subTest(operation=operation):
                self.assertEqual(route(operation=operation, direct_provider="Replit",
                    work_authorized=True)["action"], "BLOCKED")

    def test_noncanonical_operation_rejected(self):
        for operation in ("Repo.write", "repo..write", "repo. write", "repo/write",
                          "repo.write\x7f", "repo.write\n", "repo."):
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                route(operation=operation)
