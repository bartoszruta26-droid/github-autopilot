import unittest
from autopilot.test_selection import select_preflight

class TestSelectionTests(unittest.TestCase):
    def plan(self,impact,**kw):
        return select_preflight(impact,**{"suites":["core","a","b"],"mandatory":["core"],
            "path_to_suites":{"a.py":["a"],"b.py":["b"]},"mapping_complete":True,**kw})

    def test_relevant_suite_and_mandatory_are_selected_but_full_ci_remains(self):
        r=self.plan({"action":"ADVISORY_IMPACT","paths":["a.py"]})
        self.assertEqual(r["suites"],["core","a"])
        self.assertTrue(r["fullCIRequired"])

    def test_incomplete_or_unmapped_or_empty_impact_runs_all(self):
        for impact in ({"action":"FULL_FALLBACK"},{"action":"ADVISORY_IMPACT","paths":["unknown"]},
                       {"action":"ADVISORY_IMPACT","paths":[]}):
            r=self.plan(impact)
            self.assertEqual(r["suites"],["core","a","b"])
            self.assertTrue(r["fullCIRequired"])
        self.assertEqual(self.plan({"action":"ADVISORY_IMPACT","paths":["a.py"]},
                                   mapping_complete=False)["action"],"FULL_PREFLIGHT")

    def test_invalid_mandatory_or_mapping_rejected(self):
        for kw in ({"mandatory":["unknown"]},{"path_to_suites":{"a.py":["unknown"]}},
                   {"mapping_complete":1}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.plan({"action":"ADVISORY_IMPACT","paths":["a.py"]},**kw)
