import os
import unittest
from autopilot.native_identity import canonicalize_frame
from autopilot.native_resource_compare import measure_resources

class ResourceBenchmarkTests(unittest.TestCase):
    def test_isolated_serial_measurement(self):
        r=measure_resources(canonicalize_frame,(3,27,3),1,11)
        self.assertTrue(r["equivalent"])
        self.assertEqual(r["timings"]["samples"],11)
        self.assertGreater(r["peakRssKiB"],0)
        self.assertGreaterEqual(r["cpuSeconds"],0)
        self.assertIsNone(r["energyJoules"])
        self.assertIsNone(r["temperatureC"])
    def test_mismatch_and_invalid_workers(self):
        with self.assertRaises(RuntimeError):
            measure_resources(lambda _:b"bad",(3,27,3),1,11)
        with self.assertRaises(ValueError):
            measure_resources(canonicalize_frame,(3,27,3),0,11)
    @unittest.skipUnless(len(os.sched_getaffinity(0))>=4,"four CPUs required")
    def test_persistent_pool(self):
        r=measure_resources(canonicalize_frame,(3,27,3),4,11)
        self.assertEqual(r["workers"],4)
        self.assertEqual(r["mode"],"persistent")
        self.assertGreaterEqual(r["shutdownNs"],0)
