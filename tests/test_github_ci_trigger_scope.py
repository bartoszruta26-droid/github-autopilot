"""An observation for one trigger is not evidence from another trigger."""
import unittest
from urllib.parse import parse_qs, urlsplit

from autopilot.ci_diagnostics import diagnose_required_workflows
from autopilot.github_ci_reader import GitHubCIReader


class TriggerScopeTest(unittest.TestCase):
    def test_wrong_trigger_for_exact_sha_does_not_reach_job_reader(self):
        repo, ref, sha="fixture/project","refs/heads/dev","a"*40
        run=dict(id=17, workflow_id=25, head_sha=sha, head_branch="dev", run_number=7,
                 run_attempt=2, event="workflow_dispatch", status="completed",
                 conclusion="success", updated_at="2026-12-15T07:00:00Z",
                 repository={"full_name":repo},head_repository={"full_name":repo})
        calls=[]
        def get(url, timeout):
            request=urlsplit(url)
            calls.append(request.path)
            if request.path.endswith("/workflows/25/runs"):
                self.assertEqual(parse_qs(request.query)["event"],["push"])
                return {"total_count":1,"workflow_runs":[dict(run)]}
            if request.path.endswith("/runs/17"):
                return dict(run)
            if request.path.endswith("/runs/17/attempts/2/jobs"):
                return {"total_count":1,"jobs":[dict(id=42,run_id=17,run_attempt=2,
                        head_sha=sha,name="unit",status="completed",conclusion="success")]}
            self.fail(request.path)
        requirements={25:["unit"]}
        reader=GitHubCIReader(repo=repo,ref=ref,requirements=requirements,event="push",get_json=get)
        with self.assertRaisesRegex(ValueError,"Workflow outside exact source scope"):
            reader.observe(repo,ref,sha,10)
        self.assertEqual(len(calls),1)
        run["event"]="push"
        evidence=reader.observe(repo,ref,sha,10)
        self.assertTrue(diagnose_required_workflows(sha,requirements=requirements,
                                                 observations=evidence)["allRequiredPassed"])
