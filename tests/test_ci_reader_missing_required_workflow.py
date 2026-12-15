"""An absent required workflow must remain visible in the aggregate CI evidence."""
import unittest
from urllib.parse import urlsplit

from autopilot.ci_diagnostics import diagnose_required_workflows
from autopilot.github_ci_reader import GitHubCIReader


class MissingRequiredWorkflowReaderTest(unittest.TestCase):
    def test_one_empty_workflow_inventory_cannot_be_reported_as_full_ci_success(self):
        repo, ref, sha = "demo/fixture", "refs/heads/review", "b"*40
        requirements = {21:["unit"], 37:["docs"]}
        runs = {
            number:dict(id=500+number,workflow_id=number,head_sha=sha,head_branch="review",
                        run_number=1,run_attempt=1,event="push",status="completed",
                        conclusion="success",updated_at="2026-12-15T04:00:00Z",
                        repository={"full_name":repo},head_repository={"full_name":repo})
            for number in requirements
        }
        observed_ids = {21}
        jobs_requested = []

        def fake(url, timeout):
            segments = urlsplit(url).path.split("/")
            if segments[-1] == "runs":
                number = int(segments[-2])
                rows = [dict(runs[number])] if number in observed_ids else []
                return {"total_count":len(rows),"workflow_runs":rows}
            if segments[-1] == "jobs":
                number = int(segments[-4])-500
                jobs_requested.append(number)
                return {"total_count":1,"jobs":[dict(id=900+number,run_id=500+number,
                    run_attempt=1,head_sha=sha,name=requirements[number][0],
                    status="completed",conclusion="success")]}
            if segments[-2] == "runs":
                return dict(runs[int(segments[-1])-500])
            raise AssertionError(url)

        reader = GitHubCIReader(repo=repo,ref=ref,event="push",
                               requirements=requirements,get_json=fake)
        sample = reader.observe(repo,ref,sha,10)
        partial = diagnose_required_workflows(sha,requirements=requirements,observations=sample)
        self.assertFalse(partial["allRequiredPassed"])
        self.assertEqual([row["state"] for row in partial["workflows"]],["PASS","MISSING"])
        self.assertEqual(partial["workflows"][1]["reason"],"NO_OBSERVED_RUN")
        self.assertEqual(jobs_requested,[21])

        observed_ids.add(37)
        sample = reader.observe(repo,ref,sha,10)
        full = diagnose_required_workflows(sha,requirements=requirements,observations=sample)
        self.assertTrue(full["allRequiredPassed"])
        self.assertEqual(jobs_requested,[21,21,37])
