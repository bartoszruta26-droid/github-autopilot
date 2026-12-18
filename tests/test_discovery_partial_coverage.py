"""A partially covered advisory integration plan keeps every unmet requirement visible."""
from copy import deepcopy
from itertools import permutations
import unittest

from autopilot.discovery import select_discovered


class PartialDiscoveryEvidence(unittest.TestCase):
    def test_coverage_and_unmet_requirements_are_distinct_for_all_inventory_orders(self):
        context = {"session": "fixture", "scope": "own-repo", "generation": "one"}

        def entry(identity, kind, capabilities, status="AVAILABLE"):
            return dict(id=identity, kind=kind, capabilities=capabilities,
                        authorized=capabilities[:], status=status, evidence="fixture",
                        cost=1, **context)

        read = entry("mcp__GitHub__read", "tool", ["repo.read"])
        guide = entry("skills://plugins/fixture/review", "skill", ["guidance.review"])
        optional = entry("mcp__Fixture__format", "tool", ["qa.format"])
        pending = entry("mcp__Fixture__review", "tool", ["qa.review"], "UNKNOWN")
        requirements = ["qa.review", "repo.read", "ci.read", "guidance.review"]
        for inventory in permutations([read, guide, optional, pending]):
            with self.subTest(ids=[row["id"] for row in inventory]):
                before = deepcopy(inventory)
                plan = select_discovered(requirements, inventory, **context)
                self.assertEqual(plan, {
                    "selected": [read["id"], guide["id"]],
                    "coverage": {read["id"]: ["repo.read"], guide["id"]: ["guidance.review"]},
                    "missing": ["ci.read", "qa.review"],
                    "excluded": [{"id": pending["id"], "reason": "UNKNOWN"}],
                })
                self.assertEqual(inventory, before)


if __name__ == "__main__":
    unittest.main()
