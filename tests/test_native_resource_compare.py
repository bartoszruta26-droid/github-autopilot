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

    def test_native_rejection_is_exercised_in_both_modes(self):
        from unittest.mock import Mock, patch
        from autopilot.native_resource_compare import check_modes
        lib=Mock()
        lib.canonicalize.side_effect=lambda frame,**kwargs:canonicalize_frame(frame)
        with patch("autopilot.native_ffi_compare.fixtures",
                   return_value=iter([b"APNC1\n",b"INVALID"])):
            self.assertEqual(check_modes(canonicalize_frame,lib),2)
        self.assertEqual(lib.canonicalize.call_count,4)
        self.assertEqual({call.kwargs["reuse"] for call in lib.canonicalize.call_args_list},{True,False})
        lib.canonicalize.side_effect=None
        lib.canonicalize.return_value=b"APNC1\n"
        with patch("autopilot.native_ffi_compare.fixtures",return_value=iter([b"INVALID"])):
            with self.assertRaises(RuntimeError):
                check_modes(canonicalize_frame,lib)


    def test_invalid_resource_observations(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from autopilot.native_resource_compare import snapshot
        for cpu,rss in ((float("nan"),1),(float("inf"),1),(-1,1),(0,0),(0,True)):
            with self.subTest(cpu=cpu,rss=rss),patch(
                    "autopilot.native_resource_compare.resource.getrusage",
                    return_value=SimpleNamespace(ru_utime=cpu,ru_stime=0,ru_maxrss=rss)):
                with self.assertRaises(RuntimeError):
                    snapshot()

    def test_invalid_backend_rejected_before_fixture_allocation(self):
        from unittest.mock import patch
        with patch("autopilot.native_resource_compare.fixtures") as build:
            with self.assertRaises(ValueError):
                measure_resources(None,(3,27,3),1,11)
            build.assert_not_called()

    def test_fixture_identity_matches_parallel_benchmark(self):
        from autopilot.native_parallel_compare import fixtures, fixture_digest
        r=measure_resources(canonicalize_frame,(3,27,3),1,11)
        self.assertEqual(r["fixtureSha256"],fixture_digest(fixtures(3,27,3)))
