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

    def test_full_ci_failure_outside_selected_tests_is_false_negative(self):
        from autopilot.test_selection import audit_preflight
        plan=self.plan({"action":"ADVISORY_IMPACT","paths":["a.py"]})
        def audit(results,**kw):
            return audit_preflight(plan,**{"expected_head":"a"*40,"observed_head":"a"*40,
                         "full_results":results,"evidence_verified":True,**kw})
        self.assertEqual(audit({"core":"PASS","a":"PASS","b":"FAIL"})["missedFailures"],["b"])
        self.assertEqual(audit({"core":"PASS","a":"FAIL","b":"PASS"})["decision"],"OBSERVED_COVERAGE")
        self.assertEqual(audit({"core":"PASS","a":"PASS","b":"PASS"})["decision"],"NO_FAILURE_OBSERVED")
        self.assertEqual(audit({"core":"PASS","a":"PASS","b":"NOT_RUN"})["decision"],"PARTIAL")
        self.assertEqual(audit({"core":"PASS","a":"PASS","b":"FAIL"},observed_head="b"*40)["decision"],"PARTIAL")
        self.assertEqual(audit({"core":"PASS","a":"PASS","b":"FAIL"},evidence_verified=False)["decision"],"PARTIAL")
        self.assertTrue(audit({"core":"PASS","a":"PASS","b":"FAIL"})["fullCIRequired"])

    def test_overlapping_changes_keep_each_suite_once_in_inventory_order(self):
        suites = ["core", "audit", "parser", "slow"]
        mapping = {"a.py": ["parser", "audit"], "b.py": ["parser", "core"]}
        for paths in (["a.py", "b.py", "a.py"], ["b.py", "a.py", "b.py"]):
            with self.subTest(paths=paths):
                result = self.plan({"action": "ADVISORY_IMPACT", "paths": paths},
                                   suites=suites, path_to_suites=mapping)
                self.assertEqual(result["suites"], ["core", "audit", "parser"])
                self.assertTrue(result["fullCIRequired"])
        self.assertEqual(mapping, {"a.py": ["parser", "audit"], "b.py": ["parser", "core"]})

    def test_one_unmapped_change_prevents_partially_selected_preflight(self):
        result = self.plan({"action": "ADVISORY_IMPACT", "paths": ["a.py", "new.py"]})
        self.assertEqual(result["action"], "FULL_PREFLIGHT")
        self.assertEqual(result["reason"], "UNMAPPED_CHANGE")
        self.assertEqual(result["suites"], ["core", "a", "b"])
        self.assertTrue(result["fullCIRequired"])
