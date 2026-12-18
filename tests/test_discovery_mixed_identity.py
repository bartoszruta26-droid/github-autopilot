"""A synthetic inventory cannot reuse an exact tool identity as a catalog item."""
from copy import deepcopy
import unittest

from autopilot.discovery import select_discovered


class DiscoveryMixedIdentityTest(unittest.TestCase):
    def test_catalog_entry_does_not_alias_an_observed_tool(self):
        tool = {"id":"mcp__Fixture__review", "kind":"tool",
                "capabilities":["qa.review"], "authorized":["qa.review"],
                "status":"AVAILABLE", "evidence":"synthetic observation",
                "session":"session", "scope":"scope", "generation":"generation", "cost":1}
        alias = dict(tool, kind="catalog", cost=0)
        context = dict(session="session", scope="scope", generation="generation")
        for observations in ([tool, alias], [alias, tool]):
            with self.subTest(first=observations[0]["kind"]):
                before = deepcopy(observations)
                with self.assertRaisesRegex(ValueError, "Duplicate discovery identity"):
                    select_discovered(["qa.review"], observations, **context)
                self.assertEqual(observations, before)
        alias["id"] = "fixture-catalog"
        result = select_discovered(["qa.review"], [alias, tool], **context)
        self.assertEqual(result["selected"], [tool["id"]])
        self.assertEqual(result["excluded"], [
            {"id":alias["id"], "reason":"CATALOG_ONLY"},
        ])
