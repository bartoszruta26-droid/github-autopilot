"""Pure input-boundary regressions for the optional ONNX experiment."""
import unittest
from unittest.mock import patch
from autopilot.onnx_provider_compare import fixture, probe, CPU


class OnnxBenchmarkBoundaryTests(unittest.TestCase):
    def test_invalid_requests_rejected_before_runtime_or_fixture(self):
        for args in (("bad",32,1,11),(CPU,32.0,1,11),(CPU,1024,1,11),
                     (CPU,32,True,11),(CPU,32,8,11),(CPU,32,1,10),
                     (CPU,32,1,32),(CPU,32,1,11.0)):
            with self.subTest(args=args),patch("autopilot.onnx_provider_compare.fixture") as make:
                with self.assertRaises(ValueError):
                    probe(*args)
                make.assert_not_called()

    def test_fixture_size_rejected_before_optional_imports(self):
        for n in (False,32.0,0,1024):
            with self.subTest(n=n),self.assertRaises(ValueError):
                fixture(n)
