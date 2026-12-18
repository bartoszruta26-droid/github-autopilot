"""Availability observations do not let an unavailable tool win on cost."""
import unittest

from autopilot.discovery import select_discovered


def tool(name, *, status="AVAILABLE", cost=0):
    return {"id": "mcp__Fixture__" + name, "kind": "tool",
            "capabilities": ["qa.review"], "authorized": ["qa.review"],
            "status": status, "evidence": "synthetic observation",
            "session": "session", "scope": "scope", "generation": "generation",
            "cost": cost}


class DiscoveryAvailabilityTest(unittest.TestCase):
    def test_explicitly_unavailable_choices_do_not_block_available_alternative(self):
        first = tool("cheap", status="UNAVAILABLE")
        second = tool("unconfirmed", status="UNKNOWN")
        actual = tool("confirmed", cost=5)
        for items in ([first, second, actual], [actual, second, first]):
            with self.subTest(order=[item["id"] for item in items]):
                result = select_discovered(
                    ["qa.review"], items, session="session", scope="scope", generation="generation",
                )
                self.assertEqual(result["selected"], [actual["id"]])
                self.assertEqual(result["coverage"], {actual["id"]: ["qa.review"]})
                self.assertEqual(result["missing"], [])
                self.assertEqual(result["excluded"], [
                    {"id": first["id"], "reason": "UNAVAILABLE"},
                    {"id": second["id"], "reason": "UNKNOWN"},
                ])
