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
