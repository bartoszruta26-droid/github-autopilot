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

    def test_ci_report_provenance_and_all_cohorts(self):
        import contextlib,copy,io,json
        from autopilot.performance_benchmark import main,validate_ci_report
        buffer=io.StringIO()
        with contextlib.redirect_stdout(buffer):
            self.assertEqual(main(["--source-sha","a"*40,"--repeats","3"]),0)
        report=json.loads(buffer.getvalue())
        receipt={"headSha":"a"*40,"treeSha":"b"*40,"runId":42,
                 "runAttempt":1,"job":"verify"}
        expected=dict(head_sha="a"*40,tree_sha="b"*40,run_id=42,
                      run_attempt=1,job="verify",repeats=3)
        validate_ci_report(report,receipt,**expected)
        for key,value in (("headSha","c"*40),("treeSha","c"*40),
                          ("runId",43),("runAttempt",True),("job","other")):
            with self.subTest(key=key),self.assertRaises(ValueError):
                validate_ci_report(report,dict(receipt,**{key:value}),**expected)
        for group,index,field,value in (
                ("reports",0,"requested",9),("reports",0,"equivalent",1),
                ("reports",0,"sourceSha","c"*40),
                ("validationComparisons",4,"hostSpeedup",2),
                ("validationComparisons",2,"repeats",True),
                ("validationComparisons",3,"providerCallSavings",0)):
            bad=copy.deepcopy(report)
            bad[group][index][field]=value
            with self.subTest(group=group,field=field),self.assertRaises(ValueError):
                validate_ci_report(bad,receipt,**expected)
        for field,value in (("wallNs",0),("sourceSha","c"*40),
                            ("observation","HOST"),("metrics",None)):
            bad=copy.deepcopy(report)
            bad["validationComparisons"][0]["samples"]["memoized"][0][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):
                validate_ci_report(bad,receipt,**expected)
        bad=copy.deepcopy(report)
        bad["reports"][0]["samples"]["candidate"][0]=copy.deepcopy(
            bad["reports"][0]["samples"]["reference"][0])
        with self.assertRaises(ValueError):
            validate_ci_report(bad,receipt,**expected)

    def test_ci_report_rejects_relabelled_fixture_and_fabricated_ratio(self):
        import contextlib,copy,io,json
        from autopilot.performance_benchmark import main,validate_ci_report
        from autopilot.performance_evidence import summarize_samples
        buffer=io.StringIO()
        with contextlib.redirect_stdout(buffer):
            self.assertEqual(main(["--source-sha","a"*40,"--repeats","3"]),0)
        report=json.loads(buffer.getvalue())
        receipt={"headSha":"a"*40,"treeSha":"b"*40,"runId":42,
                 "runAttempt":1,"job":"verify"}
        expected=dict(head_sha="a"*40,tree_sha="b"*40,run_id=42,
                      run_attempt=1,job="verify",repeats=3)
        validate_ci_report(report,receipt,**expected)
        for group in ("reports","validationComparisons"):
            bad=copy.deepcopy(report)
            row=bad[group][0]
            row["workload"]="f"*64
            for name,cohort in row["samples"].items():
                for sample in cohort:
                    sample["workload"]=row["workload"]
                row["summary"][name]=summarize_samples(cohort,authorized=True)
            with self.subTest(group=group),self.assertRaises(ValueError):
                validate_ci_report(bad,receipt,**expected)
        for ratio in (None,True,0,1e99):
            bad=copy.deepcopy(report)
            bad["validationComparisons"][0]["localMedianRatio"]=ratio
            with self.subTest(ratio=ratio),self.assertRaises(ValueError):
                validate_ci_report(bad,receipt,**expected)

    def test_read_planning_benchmark_exercises_actual_bounded_partition(self):
        from unittest.mock import patch
        from autopilot import performance_benchmark as benchmark
        from autopilot import read_batch
        partition=getattr(read_batch,"partition_read_plan",None)
        self.assertTrue(callable(partition),"Bounded read partition is missing")
        with patch.object(benchmark,"partition_read_plan",wraps=partition,create=True) as call:
            result=benchmark.benchmark_read_planning(source_sha="a"*40,work_count=9,
                unique_count=5,repeats=3,max_batch=2,authorized=True)
        self.assertEqual(call.call_count,3)
        self.assertTrue(all(c.kwargs["max_batch"]==2 for c in call.call_args_list))
        self.assertTrue(result["equivalent"])
        self.assertIsNone(result["providerCallSavings"])
