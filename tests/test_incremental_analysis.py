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
