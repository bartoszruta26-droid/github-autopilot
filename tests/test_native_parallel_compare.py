"""Contracts for the isolated parallel benchmark."""
import unittest
from autopilot.native_identity import canonicalize_frame
from autopilot.native_parallel_compare import fixtures, verified_batch

class ParallelFixtureTests(unittest.TestCase):
    def test_equal_output_at_each_worker_count(self):
        frames=fixtures(3,27,3)
        expected=tuple(map(canonicalize_frame,frames))
        self.assertEqual(len(set(frames)),3)
        for workers in (1,2,4,8,16):
            self.assertEqual(verified_batch(canonicalize_frame,frames,expected,workers),sum(map(len,expected)))

    def test_wrong_output_is_not_credited(self):
        frames=fixtures(3,27,3)
        expected=tuple(map(canonicalize_frame,frames))
        for workers in (1,2):
            with self.assertRaisesRegex(RuntimeError,"mismatch"):
                verified_batch(lambda _:b"bad",frames,expected,workers)

    def test_invalid_bounds(self):
        for dims in ((True,27,3),(109,27,3),(1,3,4),(1,2701,1)):
            with self.assertRaises(ValueError): fixtures(*dims)
        with self.assertRaises(ValueError): verified_batch(canonicalize_frame,(),(),1)
        with self.assertRaises(ValueError): verified_batch(canonicalize_frame,(b"a",),(b"a",),3)

    def test_persistent_pool_reuse_and_closed(self):
        from concurrent.futures import ThreadPoolExecutor
        frames=fixtures(3,27,3)
        expected=tuple(map(canonicalize_frame,frames))
        with ThreadPoolExecutor(max_workers=2) as pool:
            for _ in range(3):
                self.assertEqual(verified_batch(canonicalize_frame,frames,expected,2,pool=pool),sum(map(len,expected)))
            with self.assertRaisesRegex(RuntimeError,"mismatch"):
                verified_batch(lambda _:b"bad",frames,expected,2,pool=pool)
        with self.assertRaises(RuntimeError):
            verified_batch(canonicalize_frame,frames,expected,2,pool=pool)
        with self.assertRaises(ValueError):
            verified_batch(canonicalize_frame,frames,expected,1,pool=pool)


    def test_benchmark_rejects_invalid_budget_before_expensive_fixture(self):
        from unittest.mock import patch
        from autopilot.native_parallel_compare import benchmark
        with patch("autopilot.native_parallel_compare.fixtures") as build:
            for repeats in (False,0,32,1.5):
                with self.subTest(repeats=repeats),self.assertRaises(ValueError):
                    benchmark({"python":canonicalize_frame},3,27,3,repeats)
            for backends in ({},{"python":None},{"":canonicalize_frame}):
                with self.subTest(backends=backends),self.assertRaises(ValueError):
                    benchmark(backends,3,27,3,7)
            build.assert_not_called()
