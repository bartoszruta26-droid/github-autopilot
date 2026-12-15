"""Synthetic evidence must not mix separate CI attempts or revisions."""
from copy import deepcopy
import unittest

from autopilot.ci_diagnostics import diagnose_required_workflows

HEAD = "a" * 40


def observation(workflow, run_id, *, paged):
    snapshot = {"id": run_id, "workflow_id": workflow, "head_sha": HEAD,
                "run_attempt": 2, "status": "completed", "conclusion": "success",
                "updated_at": "2026-12-14T20:00:00Z"}
    jobs = [{"id": run_id * 10 + i, "run_id": run_id, "run_attempt": 2,
             "head_sha": HEAD, "status": "completed", "conclusion": "success",
             "name": name} for i, name in enumerate(("required", "optional"))]
    base = {"run": snapshot, "runAfter": deepcopy(snapshot)}
    if paged:
        return {**base, "pageSize": 1, "jobPages": [
            {"page": number, "total_count": 2, "jobs": [jobs[number - 1]]}
            for number in (2, 1)
        ]}
    return {**base, "jobs": jobs, "jobsComplete": True}


class MixedAttemptEvidenceTests(unittest.TestCase):
    def diagnose(self, observations):
        return diagnose_required_workflows(HEAD, requirements={11: ["required"],
            12: ["required"]}, observations=observations)

    def test_complete_pages_with_stale_optional_job_are_not_success(self):
        observations = {11: observation(11, 101, paged=False),
                        12: observation(12, 102, paged=True)}
        baseline = deepcopy(observations)
        self.assertTrue(self.diagnose(observations)["allRequiredPassed"])
        self.assertEqual(observations, baseline)
        for key, bad in (("run_attempt", 1), ("head_sha", "b" * 40),
                         ("run_id", 101)):
            with self.subTest(key=key):
                stale = deepcopy(baseline)
                stale[12]["jobPages"][0]["jobs"][0][key] = bad
                before = deepcopy(stale)
                result = self.diagnose(stale)
                self.assertEqual(stale, before)
                self.assertFalse(result["allRequiredPassed"])
                good, rejected = result["workflows"]
                self.assertEqual(good["state"], "PASS")
                self.assertEqual(rejected["state"], "INCOMPLETE")
                self.assertEqual(rejected["reason"], "JOB_PROVENANCE_UNCONFIRMED")
                self.assertEqual(rejected["requiredJobIds"], [])
        self.assertTrue(self.diagnose(baseline)["allRequiredPassed"])


if __name__ == "__main__":
    unittest.main()
