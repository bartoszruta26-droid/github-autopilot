"""A provider rename requires fresh exact observations, not an alias guess."""
import unittest

from autopilot.discovery import select_discovered


def tool(identity, capability, generation, *, cost=1):
    return dict(id=identity, kind="tool", capabilities=[capability],
                authorized=[capability], status="AVAILABLE", evidence="fixture host inventory",
                session="fixture-session", scope="fixture-scope", generation=generation, cost=cost)


class RenamedProviderTests(unittest.TestCase):
    def test_only_fresh_observed_name_can_replace_previous_provider(self):
        stale = tool("mcp__Fixture_Old__inspect", "qa.check", "g1", cost=0)
        new = tool("mcp__Fixture_New__inspect", "qa.check", "g2", cost=4)
        github = tool("mcp__GitHub__read_file", "repo.read", "g2")
        wrong_role = tool("mcp__Fixture_New__read", "repo.read", "g2", cost=0)
        scope = dict(session="fixture-session", scope="fixture-scope", generation="g2")

        missing = select_discovered(["qa.check", "repo.read"], [stale, github], **scope)
        self.assertEqual(missing["selected"], [github["id"]])
        self.assertEqual(missing["missing"], ["qa.check"])

        observed = [wrong_role, stale, new, github]
        result = select_discovered(["qa.check", "repo.read"], observed, **scope)
        self.assertEqual(result["coverage"], {new["id"]: ["qa.check"], github["id"]: ["repo.read"]})
        self.assertEqual(result["missing"], [])
        self.assertEqual({row["id"]:row["reason"] for row in result["excluded"]}, {
            stale["id"]: "STALE_OBSERVATION",
            wrong_role["id"]: "NO_AUTHORIZED_CAPABILITY",
        })
