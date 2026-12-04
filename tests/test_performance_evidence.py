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
