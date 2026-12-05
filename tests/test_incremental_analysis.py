import unittest
from autopilot.incremental_analysis import index_python
from autopilot.immutable_cache import git_blob_sha

SHA="a"*40

def index(data,path="pkg/a.py",**kw):
    return index_python("Owner/Repo",SHA,path,**{"data":data,
                        "blob_sha":git_blob_sha(data),"authorized":True,**kw})

class IncrementalIndexTests(unittest.TestCase):
    def test_imports_and_symbols_from_verified_source(self):
        r=index(b"import os\nfrom . import sibling\nasync def work():\n    pass\n")
        self.assertTrue(r["complete"])
        self.assertEqual(r["imports"][1],{"module":"","level":1,"names":["sibling"]})
        self.assertEqual(r["symbols"],[{"name":"work","line":3,"kind":"AsyncFunctionDef"}])

    def test_dynamic_import_wildcard_and_parse_failure_are_incomplete(self):
        for data in (b"from x import *",b"__import__('x')",b"importlib.import_module('x')",b"def broken("):
            with self.subTest(data=data):
                self.assertFalse(index(data)["complete"])

    def test_digest_scope_and_excluded_path_are_hard_gates(self):
        with self.assertRaises(ValueError):
            index(b"pass",blob_sha="b"*40)
        with self.assertRaises(ValueError):
            index(b"pass",path=".venv/a.py")
        with self.assertRaises(PermissionError):
            index(b"pass",authorized=False)

class DependencyGraphTests(unittest.TestCase):
    def graph(self,files,**kw):
        from autopilot.incremental_analysis import dependency_graph
        indices=[index(data,path=path) for path,data in files.items()]
        return dependency_graph("Owner/Repo",SHA,indices,**{
            "expected_paths":list(files),"inventory_complete":True,**kw})

    def test_relative_import_and_package_initializer_edges(self):
        r=self.graph({"pkg/__init__.py":b"pass","pkg/a.py":b"from . import sibling",
                      "pkg/sibling.py":b"pass"})
        self.assertTrue(r["complete"])
        self.assertEqual(r["edges"]["pkg/a.py"],["pkg/__init__.py","pkg/sibling.py"])

    def test_incomplete_inventory_or_unresolved_import_falls_back(self):
        r=self.graph({"a.py":b"import missing"})
        self.assertIn("UNRESOLVED_IMPORT",r["issues"])
        r=self.graph({"a.py":b"import os"},external_roots=["os"],inventory_complete=False)
        self.assertIn("INCOMPLETE_INVENTORY",r["issues"])
        self.assertTrue(self.graph({"a.py":b"import os"},external_roots=["os"])["complete"])

    def test_reverse_impact_handles_cycles_and_unknown_change(self):
        from autopilot.incremental_analysis import impacted_paths
        graph=self.graph({"a.py":b"import b","b.py":b"import a","c.py":b"import a",
                          "unrelated.py":b"pass"})
        self.assertEqual(impacted_paths(graph,["b.py"])["paths"],["a.py","b.py","c.py"])
        self.assertEqual(impacted_paths(graph,["deleted.py"])["action"],"FULL_FALLBACK")
        self.assertEqual(impacted_paths({**graph,"complete":False},["a.py"])["action"],"FULL_FALLBACK")

    def test_old_and_new_graph_union_retains_removed_dependency_impact(self):
        from autopilot.incremental_analysis import compare_impact
        a=self.graph({"a.py":b"pass","b.py":b"import a","c.py":b"pass"})
        b={**self.graph({"a.py":b"pass","b.py":b"pass","c.py":b"import a"}),"head":"b"*40}
        self.assertEqual(compare_impact(a,b,["a.py","b.py","c.py"],change_complete=True)["paths"],["a.py","b.py","c.py"])
        self.assertEqual(compare_impact(a,b,["a.py"],change_complete=False)["action"],"FULL_FALLBACK")
        self.assertEqual(compare_impact(a,a,["a.py"],change_complete=True)["action"],"FULL_FALLBACK")

class CompilerBoundaryTests(unittest.TestCase):
    def test_ast_valid_but_compiler_invalid_source_requires_fallback(self):
        for data in (b"return 1", b"break", b"nonlocal missing"):
            with self.subTest(data=data):
                result=index(data)
                self.assertFalse(result["complete"])
                self.assertEqual(result["reason"],"PARSE_FAILED")

    def test_exact_bytes_preserve_python_encoding_declaration(self):
        data="# coding: latin-1\ns = 'é'\n".encode("latin-1")
        self.assertTrue(index(data)["complete"])

class ChangeInventoryTests(DependencyGraphTests):
    def test_omitted_changed_blob_is_detected_even_if_caller_claims_complete(self):
        from autopilot.incremental_analysis import compare_impact
        a=self.graph({"a.py":b"pass","b.py":b"pass"})
        b={**self.graph({"a.py":b"pass","b.py":b"x=1"}),"head":"b"*40}
        self.assertEqual(compare_impact(a,b,["a.py"],change_complete=True)["reason"],
                         "CHANGE_INVENTORY_INCOMPLETE")
        self.assertEqual(compare_impact(a,b,["b.py"],change_complete=True)["paths"],["b.py"])
        self.assertEqual(compare_impact({**a,"blobs":{}},b,["b.py"],change_complete=True)["reason"],
                         "GRAPH_BLOB_INVENTORY_MISSING")

    def test_graph_edge_change_without_blob_change_cannot_be_omitted(self):
        from autopilot.incremental_analysis import compare_impact
        a=self.graph({"a.py":b"pass","b.py":b"pass"})
        b={**a,"head":"b"*40,"edges":{"a.py":["b.py"],"b.py":[]}}
        self.assertEqual(compare_impact(a,b,["b.py"],change_complete=True)["reason"],
                         "CHANGE_INVENTORY_INCOMPLETE")
        self.assertEqual(compare_impact(a,b,["a.py","b.py"],change_complete=True)["paths"],["a.py","b.py"])
        bad={**b,"blobs":{**b["blobs"],"a.py":"HEAD"}}
        self.assertEqual(compare_impact(a,bad,["a.py","b.py"],change_complete=True)["reason"],
                         "GRAPH_BLOB_IDENTITY_INVALID")

class GraphDifferentialTests(unittest.TestCase):
    def test_incremental_closure_matches_independent_full_scan_on_generated_graphs(self):
        import random
        from autopilot.incremental_analysis import impacted_paths
        rng=random.Random(105)
        for size in (3,9,27,81):
            nodes=[f"m{i}.py" for i in range(size)]
            for trial in range(12):
                edges={p:sorted(q for q in nodes if rng.random()<0.08) for p in nodes}
                changed=rng.sample(nodes,min(3,size))
                expected=set(changed)
                while True:
                    updated=expected|{p for p,deps in edges.items() if expected.intersection(deps)}
                    if updated==expected:
                        break
                    expected=updated
                result=impacted_paths({"complete":True,"edges":edges},changed)
                self.assertEqual(result["action"],"ADVISORY_IMPACT")
                self.assertEqual(result["paths"],sorted(expected))
