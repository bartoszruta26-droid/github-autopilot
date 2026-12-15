"""A passed check contributes only to its exact required job name."""
import unittest

from autopilot.ci_diagnostics import diagnose_ci
import test_ci_diagnostics as fixture


class ExactRequiredJobNameTests(unittest.TestCase):
    def test_similar_successful_names_cannot_satisfy_the_required_check(self):
        for label in ("UNIT", "unit ", "unit / optional"):
            with self.subTest(label=label):
                result = diagnose_ci(fixture.SHA, fixture.run(), [fixture.job(label)],
                                     required_jobs=["unit"])
                self.assertEqual(result["state"], "INCOMPLETE")
                self.assertEqual(result["reason"], "REQUIRED_JOB_MISSING_OR_AMBIGUOUS")
                self.assertEqual(result["requiredJobIds"], [])

    def test_exact_name_supplies_the_only_required_job_id(self):
        result = diagnose_ci(fixture.SHA, fixture.run(),
                             [fixture.job("UNIT", id=202), fixture.job("unit")],
                             required_jobs=["unit"])
        self.assertEqual(result["state"], "PASS")
        self.assertEqual(result["requiredJobIds"], [201])
