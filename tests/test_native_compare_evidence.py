"""Regression gates for APNC1 synthetic timing evidence."""
import unittest
from autopilot.native_compare import summarize, fixtures
from autopilot.native_identity import MAGIC, MAX_INPUT, canonicalize_frame


class NativeCompareEvidenceTests(unittest.TestCase):
    def test_summary_rejects_non_observations(self):
        for values in ([], [0], [-1], [float("nan")], [float("inf")],
                       [True], ["12"], [1, float("-inf")], [10**1000]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                summarize(values)

    def test_summary_snapshots_values_and_uses_nearest_rank(self):
        values=list(range(1,21))
        report=summarize(values)
        values[0]=100
        self.assertEqual(report["samples"],20)
        self.assertEqual(report["medianNs"],10.5)
        self.assertEqual(report["p95Ns"],19)
        self.assertEqual(report["rawNs"],list(range(1,21)))

    def test_exact_input_boundaries_are_in_differential_corpus(self):
        frames=list(fixtures())
        accepted=[f for f in frames if len(f)==MAX_INPUT and f.startswith(MAGIC)]
        self.assertTrue(accepted)
        self.assertTrue(any(canonicalize_frame(f)==f.replace(b"Owner/Repo",b"owner/repo",1)
                            for f in accepted))
        self.assertTrue(any(len(f)==MAX_INPUT+1 for f in frames))

    def test_workload_limits_are_checked_before_allocation(self):
        from autopilot.native_compare import benchmark_frame, WORKLOADS
        from unittest.mock import patch
        for work in WORKLOADS:
            frame=benchmark_frame(*work,7)
            self.assertLessEqual(len(frame),MAX_INPUT)
            self.assertTrue(canonicalize_frame(frame).startswith(MAGIC))
        with patch("autopilot.native_compare.record",wraps=__import__(
                "autopilot.native_identity_check",fromlist=["record"]).record) as record:
            for args in ((True,1,1,7),(0,1,0,7),(3,4,0,7),(3,1,-1,7),
                         (10001,1,0,7),(2,1,MAX_INPUT,7),(3,1,0,101)):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    benchmark_frame(*args)
            self.assertEqual(record.call_count,1)  # Size calculation only.
