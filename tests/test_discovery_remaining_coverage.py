"""Synthetic test of discovery ranking against the remaining capabilities."""
from itertools import permutations
import unittest

from autopilot.discovery import select_discovered


def tool(name, capabilities, cost):
    return {"id": "mcp__Fixture__" + name, "kind": "tool",
            "capabilities": capabilities, "authorized": capabilities,
            "status": "AVAILABLE", "evidence": "synthetic observation",
            "session": "session", "scope": "scope", "generation": "generation",
            "cost": cost}


class RemainingCoverageTest(unittest.TestCase):
    def test_overlap_is_not_counted_as_new_coverage(self):
        broad = tool("broad", ["qa.one", "qa.two", "qa.three"], 1)
        overlap = tool("overlap", ["qa.one", "qa.two", "qa.four"], 2)
        complement = tool("complement", ["qa.four", "qa.five"], 3)
        for items in permutations((broad, overlap, complement)):
            with self.subTest(order=[item["id"] for item in items]):
                result = select_discovered(
                    ["qa.one", "qa.two", "qa.three", "qa.four", "qa.five"],
                    items, session="session", scope="scope", generation="generation",
                )
                self.assertEqual(result["selected"], [broad["id"], complement["id"]])
                self.assertEqual(result["coverage"], {
                    broad["id"]: ["qa.one", "qa.three", "qa.two"],
                    complement["id"]: ["qa.five", "qa.four"],
                })
                self.assertEqual(result["missing"], [])
                self.assertEqual(result["excluded"], [])
