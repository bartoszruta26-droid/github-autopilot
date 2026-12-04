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
