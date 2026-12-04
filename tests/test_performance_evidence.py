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
