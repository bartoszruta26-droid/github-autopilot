import unittest
from autopilot.incremental_analysis import python_surface

class IncrementalAnalysisTests(unittest.TestCase):
    def test_extract_surface_without_executing_code(self):
        result=python_surface(b"import os\nfrom pathlib import Path\nclass Thing: pass\nraise RuntimeError()")
        self.assertEqual(result["symbols"],["Thing"])
        self.assertEqual(result["imports"],["os","pathlib"])
        self.assertTrue(result["complete"])

    def test_uncertain_sources_require_fallback(self):
        for data in (b"from . import a",b"from x import *",b"__import__('x')",b"def :"):
            with self.subTest(data=data):
                self.assertFalse(python_surface(data)["complete"])
        self.assertFalse(python_surface(b"abc",max_bytes=1)["complete"])


    def test_fast_selection_never_removes_full_ci(self):
        from autopilot.incremental_analysis import select_fast_tests
        args=dict(mapping={"a.py":["tests/test_a.py"]},
                  inventory=["tests/test_a.py","tests/test_b.py"],complete=True,authorized=True)
        p=select_fast_tests(["a.py"],**args)
        self.assertEqual(p["fastTests"],["tests/test_a.py"])
        self.assertTrue(p["fullCIRequired"])
        self.assertEqual(len(select_fast_tests(["unknown.py"],**args)["fastTests"]),2)
        self.assertTrue(select_fast_tests([],**args)["fallback"])


    def test_independent_wave_uses_distinct_branch_and_operation(self):
        from autopilot.incremental_analysis import independent_wave
        a=dict(id="a",operation="op-a",repository="o/r",branch="dev",head="a"*40,ready=True)
        b=dict(a,id="b",operation="op-b")
        c=dict(a,id="c",operation="op-c",branch="other")
        p=independent_wave([a,b,c],authorized=True,max_workers=3)
        self.assertEqual([x["id"] for x in p["selected"]],["a","c"])
        self.assertEqual(p["excluded"],[{"id":"b","reason":"RESOURCE_CONFLICT"}])
        self.assertFalse(p["dispatchAuthorized"])
        with self.assertRaises(ValueError):
            independent_wave([a,dict(b,operation="op-a")],authorized=True,max_workers=3)


    def test_reverse_impact_traverses_transitive_cycles_and_falls_back(self):
        from autopilot.incremental_analysis import affected_paths
        graph={"a.py":["b.py"],"b.py":["a.py"],"c.py":["b.py"],"d.py":[]}
        args=dict(complete=True,authorized=True)
        self.assertEqual(affected_paths(["a.py"],graph,**args)["paths"],["a.py","b.py","c.py"])
        self.assertTrue(affected_paths(["deleted.py"],graph,**args)["fallback"])
        self.assertTrue(affected_paths(["a.py"],dict(graph,**{"d.py":["missing.py"]}),**args)["fallback"])


    def test_ci_or_build_change_requires_full_early_test_inventory(self):
        from autopilot.incremental_analysis import select_fast_tests
        args=dict(mapping={".github/workflows/ci.yml":["tests/test_a.py"]},
                  inventory=["tests/test_a.py","tests/test_b.py"],complete=True,authorized=True)
        result=select_fast_tests([".github/workflows/ci.yml"],**args)
        self.assertEqual(len(result["fastTests"]),2)
        self.assertIn("BUILD_OR_CI_CHANGE",result["reasons"])
        with self.assertRaises(ValueError):
            select_fast_tests([],**dict(args,inventory=[]))


    def test_wave_rejects_conflicting_heads_and_supports_repository_exclusion(self):
        from autopilot.incremental_analysis import independent_wave
        a=dict(id="a",operation="a",repository="o/r",branch="dev",head="a"*40,ready=True)
        b=dict(a,id="b",operation="b",branch="other")
        self.assertEqual(len(independent_wave([a,b],authorized=True,max_workers=3,
                           conflict_policy="repository")["selected"]),1)
        with self.assertRaises(ValueError):
            independent_wave([a,dict(b,branch="dev",head="b"*40)],authorized=True,max_workers=3)
