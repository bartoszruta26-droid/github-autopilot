import unittest
from autopilot.performance_benchmark import fixture,reference_keys

class BenchmarkTests(unittest.TestCase):
    def test_fixture_identity_and_unique_count(self):
        for size in (3,9,27):
            rows,digest=fixture(size,unique_count=3)
            self.assertEqual(len(rows),size)
            self.assertEqual(len(reference_keys(rows)),3)
            self.assertEqual(fixture(size,unique_count=3)[1],digest)
        self.assertNotEqual(fixture(9,unique_count=3)[1],fixture(9,unique_count=4)[1])

    def test_fixture_rejects_unbounded_or_invalid_sizes(self):
        for a,b in ((0,1),(3,4),(True,1),(10001,1)):
            with self.subTest(a=a,b=b), self.assertRaises(ValueError):
                fixture(a,unique_count=b)


    def test_actual_microbenchmark_retains_observed_times_and_equivalence(self):
        from autopilot.performance_benchmark import benchmark_read_planning
        r=benchmark_read_planning(source_sha="a"*40,work_count=9,unique_count=3,
                                  repeats=3,authorized=True)
        self.assertEqual(r["observation"],"SYNTHETIC")
        self.assertTrue(r["equivalent"])
        self.assertEqual(len(r["samples"]["candidate"]),3)
        self.assertTrue(all(x["wallNs"]>0 for x in r["samples"]["candidate"]))
        self.assertIsNone(r["hostSpeedup"])
        self.assertIsNone(r["providerCallSavings"])
        with self.assertRaises(PermissionError):
            benchmark_read_planning(source_sha="a"*40,work_count=9,unique_count=3,
                                    repeats=3,authorized=False)


    def test_cli_report_is_json_and_never_host_evidence(self):
        import contextlib
        import io
        import json
        from autopilot.performance_benchmark import main
        buffer=io.StringIO()
        with contextlib.redirect_stdout(buffer):
            result=main(["--source-sha","a"*40,"--repeats","3"])
        report=json.loads(buffer.getvalue())
        self.assertEqual(result,0)
        self.assertEqual(report["observation"],"SYNTHETIC")
        self.assertEqual([x["requested"] for x in report["reports"]],[3,9,27])
        self.assertTrue(all(x["equivalent"] for x in report["reports"]))
        comparisons=report["validationComparisons"]
        self.assertEqual([(x["requested"],x["unique"]) for x in comparisons],
                         [(3,3),(9,3),(27,3),(27,27),(270,27)])
        self.assertTrue(all(x["equivalent"] and x["hostSpeedup"] is None for x in comparisons))

    def test_candidate_uses_released_planner_and_never_credits_host_calls(self):
        from unittest.mock import patch
        from autopilot import performance_benchmark as benchmark
        with patch.object(benchmark,"plan_reads",wraps=benchmark.plan_reads) as call:
            result=benchmark.benchmark_read_planning(source_sha="a"*40,work_count=27,
                unique_count=9,repeats=3,authorized=True)
        self.assertEqual(call.call_count,3)
        self.assertEqual(call.call_args.kwargs["max_reads"],9)
        self.assertTrue(result["equivalent"])
        self.assertIn("also validates",result["comparison"])
        self.assertIsNone(result["providerCallSavings"])

    def test_validation_reuse_benchmark_compares_entire_plan_and_reports_local_only(self):
        from autopilot.performance_benchmark import benchmark_validation_reuse
        for unique in (3,27):
            result=benchmark_validation_reuse(source_sha="a"*40,work_count=27,
                        unique_count=unique,repeats=3,authorized=True)
            self.assertTrue(result["equivalent"])
            self.assertGreater(result["localMedianRatio"],0)
            self.assertEqual(len(result["samples"]["uncached"]),3)
            self.assertIsNone(result["hostSpeedup"])
            self.assertIsNone(result["providerCallSavings"])
