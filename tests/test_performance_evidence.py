import unittest
from autopilot.performance_evidence import validate_sample


def sample(**kw):
    return {"run":"run-a", "receipt":"proof-a", "sourceSha":"a"*40,
            "workload":"b"*64, "environment":"local-test", "observation":"SYNTHETIC",
            "wallNs":100, "phaseNs":{"model":None,"transport":50,"local":10,"ci":None,"other":None},
            "metrics":{"calls":4,"bytes":1000,"verifiedUnits":1,"regressions":0}, **kw}


class PerformanceEvidenceTests(unittest.TestCase):
    def test_explicit_unknowns_accepted(self):
        self.assertTrue(validate_sample(sample()))
        self.assertTrue(validate_sample(sample(wallNs=None)))

    def test_invalid_identity_and_measurement_rejected(self):
        for changes in ({"sourceSha":"short"},{"workload":"bad"},{"wallNs":True},
                        {"wallNs":0},{"wallNs":20},{"observation":"ESTIMATE"},
                        {"metrics":{"calls":1}}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_sample(sample(**changes))


    def test_summary_rejects_mixed_and_replayed_evidence(self):
        from autopilot.performance_evidence import summarize_samples
        for changes in ({"observation":"HOST"},{"sourceSha":"c"*40},{"receipt":"proof-a"}):
            second = sample(**{"run":"run-b","receipt":"proof-b",**changes})
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                summarize_samples([sample(),second],authorized=True)

    def test_summary_reports_median_p95_and_unknown(self):
        from autopilot.performance_evidence import summarize_samples
        s = summarize_samples([sample(),sample(run="b",receipt="b",wallNs=200)],authorized=True)
        self.assertEqual(s["wallNs"]["median"],150)
        self.assertEqual(s["wallNs"]["p95"],200)
        self.assertIsNone(s["phaseNs"]["model"]["median"])
        with self.assertRaises(PermissionError):
            summarize_samples([sample()],authorized=False)


    def test_series_avoids_redundant_sorting(self):
        from unittest.mock import patch
        from autopilot.performance_evidence import _series
        with patch("autopilot.performance_evidence.sorted", wraps=sorted, create=True) as outer:
            with patch("statistics.sorted", wraps=sorted, create=True) as inner:
                self.assertEqual(_series([20, 10, 30, 40]),
                                 dict(observed=4,total=4,median=25.0,p95=40))
                self.assertLessEqual(outer.call_count + inner.call_count, 1)
                outer.reset_mock()
                inner.reset_mock()
                self.assertEqual(_series([20, None, 10]),
                                 dict(observed=2,total=3,median=None,p95=None))
                self.assertEqual(outer.call_count + inner.call_count, 0)
        self.assertEqual(_series([30, 10, 20]),
                         dict(observed=3,total=3,median=20,p95=30))
        self.assertEqual(_series([None, None]),
                         dict(observed=0,total=2,median=None,p95=None))

    def test_amdahl_hypothesis(self):
        from autopilot.performance_evidence import amdahl
        self.assertAlmostEqual(amdahl(.05,100),1/.9505)
        with self.assertRaises(ValueError):
            amdahl(True,100)

    def test_amdahl_finite_endpoint(self):
        import sys
        from autopilot.performance_evidence import amdahl
        self.assertEqual(amdahl(1, sys.float_info.max), sys.float_info.max)
        self.assertEqual(amdahl(0, sys.float_info.max), 1.0)

    def test_amdahl_invalid_oversized_integer(self):
        from autopilot.performance_evidence import amdahl
        for fraction, speed in ((10**400, 2), (0.5, 10**400)):
            with self.subTest(fraction=fraction, speed=speed):
                with self.assertRaises(ValueError):
                    amdahl(fraction, speed)

    def test_comparison_preserves_gates_and_requires_samples(self):
        from autopilot.performance_evidence import compare_cohorts
        a=[sample(run=str(i),receipt="a"+str(i)) for i in range(3)]
        b=[sample(run="b"+str(i),receipt="b"+str(i),sourceSha="c"*40,wallNs=80) for i in range(3)]
        gates=dict(authorization=True,verification=True,fullCI=True)
        self.assertEqual(compare_cohorts(a,b,authorized=True,required_gates=gates)["speedup"],1.25)
        self.assertEqual(compare_cohorts(a,b[:1],authorized=True,required_gates=gates)["decision"],"PARTIAL")
        self.assertEqual(compare_cohorts(a,b,authorized=True,required_gates=dict(gates,fullCI=False))["decision"],"BLOCKED")


    def test_compare_handles_mixed_sequence_types_and_rejects_bad_baseline(self):
        from autopilot.performance_evidence import compare_cohorts
        a=[sample(run=str(i),receipt="a"+str(i)) for i in range(3)]
        b=tuple(sample(run="b"+str(i),receipt="b"+str(i),wallNs=80) for i in range(3))
        gates=dict(authorization=True,verification=True,fullCI=True)
        self.assertEqual(compare_cohorts(a,b,authorized=True,required_gates=gates)["decision"],"PASS")
        a[0]["metrics"]["regressions"]=1
        self.assertEqual(compare_cohorts(a,b,authorized=True,required_gates=gates)["reason"],"REGRESSION")


    def test_tail_latency_and_bounded_values(self):
        from autopilot.performance_evidence import compare_cohorts
        a=[sample(run=str(i),receipt="a"+str(i)) for i in range(3)]
        b=[sample(run="b"+str(i),receipt="b"+str(i),wallNs=80 if i<2 else 200) for i in range(3)]
        gates=dict(authorization=True,verification=True,fullCI=True)
        self.assertEqual(compare_cohorts(a,b,authorized=True,required_gates=gates)["reason"],"TAIL_LATENCY_REGRESSION")
        with self.assertRaises(ValueError):
            validate_sample(sample(wallNs=2**63))
        with self.assertRaises(ValueError):
            validate_sample(sample(receipt="   "))


    def test_tail_latency_preserves_integer_precision(self):
        from autopilot.performance_evidence import compare_cohorts
        a = [sample(run=str(i), receipt="a"+str(i), wallNs=2**63-2) for i in range(3)]
        b = [sample(run="b"+str(i), receipt="b"+str(i), wallNs=2**63-1) for i in range(3)]
        gates = dict(authorization=True, verification=True, fullCI=True)
        for ratio in (1, 1.0):
            with self.subTest(ratio=ratio):
                result = compare_cohorts(a, b, authorized=True, required_gates=gates,
                                         max_p95_ratio=ratio)
                self.assertEqual(result["reason"], "TAIL_LATENCY_REGRESSION")

    def test_oversized_numeric_comparison_parameters(self):
        from autopilot.performance_evidence import compare_cohorts
        gates = dict(authorization=True, verification=True, fullCI=True)
        for field in ("min_speedup", "max_p95_ratio"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare_cohorts([], [], authorized=True, required_gates=gates,
                                **{field: 10**400})

    def test_local_sample_records_only_synthetic_observation(self):
        from autopilot.performance_evidence import record_local_sample
        args=dict(run="a",receipt="a",source_sha="a"*40,workload="b"*64,
                  environment="test",expected=3,authorized=True)
        s=record_local_sample(lambda:1+2,clock=iter([10,20]).__next__,**args)
        self.assertEqual((s["observation"],s["wallNs"],s["metrics"]["verifiedUnits"]),("SYNTHETIC",10,1))
        self.assertIsNone(s["metrics"]["calls"])
        s=record_local_sample(lambda:4,clock=iter([10,20]).__next__,**args)
        self.assertEqual(s["metrics"]["regressions"],1)
        with self.assertRaises(ValueError):
            record_local_sample(lambda:3,clock=iter([20,10]).__next__,**args)

    def test_local_sample_evaluates_equivalence_once(self):
        from autopilot.performance_evidence import record_local_sample
        class Result:
            checks=0
            def __eq__(self, other):
                self.checks+=1
                return self.checks==1
        value=Result()
        s=record_local_sample(lambda:value,run="a",receipt="a",source_sha="a"*40,
                              workload="b"*64,environment="test",expected=3,
                              authorized=True,clock=iter([10,20]).__next__)
        self.assertEqual(value.checks,1)
        self.assertEqual((s["metrics"]["verifiedUnits"],s["metrics"]["regressions"]),(1,0))
