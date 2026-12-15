"""CI repair diagnosis must not attribute failures to a passing required job."""
import unittest

from autopilot.ci_diagnostics import diagnose_ci, plan_repair

HEAD = "a" * 40


def job(name, identity, outcome):
    return {"id": identity, "name": name, "status": "completed",
            "conclusion": outcome, "run_id": 41, "run_attempt": 2, "head_sha": HEAD}


class OptionalFailureScopeTest(unittest.TestCase):
    def test_optional_failure_does_not_authorize_repair_of_a_passing_required_job(self):
        run = {"id": 41, "run_attempt": 2, "head_sha": HEAD,
               "status": "completed", "conclusion": "failure"}
        for cause in ("TEST_FAILURE", "BUILD_FAILURE"):
            with self.subTest(cause=cause):
                result = diagnose_ci(HEAD, run,
                    [job("unit", 11, "success"), job("optional", 12, "failure")],
                    required_jobs=["unit"], failure_cause=cause)
                self.assertEqual((result["state"], result["reason"], result["requiredJobIds"]),
                                 ("UNKNOWN_FAILURE", "ROOT_CAUSE_UNCONFIRMED", [11]))
                self.assertEqual(plan_repair(result, authorized=True, reproduced=True,
                                             scope_confirmed=True)["action"], "INSPECT")

                required_failure = diagnose_ci(HEAD, run,
                    [job("unit", 11, "failure"), job("optional", 12, "success")],
                    required_jobs=["unit"], failure_cause=cause)
                self.assertEqual(required_failure["state"], "CODE_FAILURE")


if __name__ == "__main__":
    unittest.main()
