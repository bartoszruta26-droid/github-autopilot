"""GitHub Actions reader: controlled transport, exact scope and attempt."""
import unittest
from urllib.parse import urlsplit, parse_qs
from autopilot.github_ci_reader import GitHubCIReader
from autopilot.ci_diagnostics import diagnose_required_workflows

REPO="owner/project"
REF="refs/heads/feature/ci"
SHA="a"*40
TREE="b"*40


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        self.run={"id":123,"workflow_id":11,"head_sha":SHA,"head_branch":"feature/ci",
                  "run_number":7,"run_attempt":2,"event":"push","status":"completed",
                  "conclusion":"success","updated_at":"2026-12-05T07:00:00Z",
                  "repository":{"full_name":REPO},"head_repository":{"full_name":REPO}}
        self.job={"id":222,"run_id":123,"run_attempt":2,"head_sha":SHA,"name":"unit",
                  "status":"completed","conclusion":"success"}
        self.reader=GitHubCIReader(repo=REPO,ref=REF,requirements={11:["unit"]},
                                   event="push",get_json=self.get)
    def get(self,url,timeout):
        self.calls.append(url)
        path=urlsplit(url).path
        if path.endswith("/git/ref/heads/feature%2Fci"):
            return {"ref":REF,"object":{"type":"commit","sha":SHA}}
        if path.endswith("/git/commits/"+SHA):
            return {"sha":SHA,"tree":{"sha":TREE}}
        if path.endswith("/workflows/11/runs"):
            self.assertEqual(parse_qs(urlsplit(url).query)["head_sha"],[SHA])
            return {"total_count":1,"workflow_runs":[dict(self.run)]}
        if path.endswith("/runs/123/attempts/2/jobs"):
            return {"total_count":1,"jobs":[dict(self.job)]}
        if path.endswith("/runs/123"):
            return dict(self.run)
        raise AssertionError(url)
    def test_exact_ref_and_attempt(self):
        self.assertEqual(self.reader.read_ref(REPO,REF,10),(SHA,TREE))
        obs=self.reader.observe(REPO,REF,SHA,10)
        result=diagnose_required_workflows(SHA,requirements={11:["unit"]},observations=obs)
        self.assertTrue(result["allRequiredPassed"])
        self.assertTrue(any("/attempts/2/jobs?" in x for x in self.calls))
    def test_scope_and_wrong_head_repository(self):
        with self.assertRaises(ValueError):
            self.reader.observe("other/project",REF,SHA,10)
        self.run["head_repository"]={"full_name":"other/project"}
        with self.assertRaises(ValueError):
            self.reader.observe(REPO,REF,SHA,10)
    def test_pending_run_does_not_fetch_jobs(self):
        self.run.update(status="queued",conclusion=None)
        obs=self.reader.observe(REPO,REF,SHA,10)
        self.assertEqual(diagnose_required_workflows(SHA,requirements={11:["unit"]},
                         observations=obs)["workflows"][0]["state"],"WAITING")
        self.assertFalse(any("/jobs?" in x for x in self.calls))
    def test_new_attempt_during_read_is_not_pass(self):
        original=self.reader.get_json
        def racing(url,timeout):
            row=original(url,timeout)
            if urlsplit(url).path.endswith("/runs/123"):
                row["run_attempt"]=3
            return row
        self.reader.get_json=racing
        self.assertEqual(self.reader.observe(REPO,REF,SHA,10),{})
    def test_wrong_job_attempt_never_passes(self):
        self.job["run_attempt"]=1
        obs=self.reader.observe(REPO,REF,SHA,10)
        self.assertFalse(diagnose_required_workflows(SHA,requirements={11:["unit"]},
                         observations=obs)["allRequiredPassed"])
    def test_unbounded_inventory_refused(self):
        original=self.reader.get_json
        def excessive(url,timeout):
            if "/workflows/" in url:
                return {"total_count":1001,"workflow_runs":[]}
            return original(url,timeout)
        self.reader.get_json=excessive
        with self.assertRaises(ValueError):
            self.reader.observe(REPO,REF,SHA,10)

    def test_stable_job_snapshot_is_discarded_if_the_latest_run_changes(self):
        for final_inventory in ("newer", "missing"):
            with self.subTest(final_inventory=final_inventory):
                run_lists, run_details, job_lists = [], [], []
                original = self.get

                def transport(url, timeout):
                    path = urlsplit(url).path
                    if path.endswith("/workflows/11/runs"):
                        run_lists.append(path)
                        if len(run_lists) == 2:
                            if final_inventory == "missing":
                                return {"total_count": 0, "workflow_runs": []}
                            newer = dict(self.run, id=124, run_number=8,
                                         status="queued", conclusion=None)
                            return {"total_count": 2, "workflow_runs": [self.run, newer]}
                    if path.endswith("/runs/123"):
                        run_details.append(path)
                    if path.endswith("/attempts/2/jobs"):
                        job_lists.append(path)
                    return original(url, timeout)

                self.reader.get_json = transport
                obs = self.reader.observe(REPO, REF, SHA, 10)
                self.assertEqual(obs, {})
                result = diagnose_required_workflows(SHA, requirements={11: ["unit"]},
                                                     observations=obs)
                self.assertFalse(result["allRequiredPassed"])
                self.assertEqual((len(run_lists), len(run_details), len(job_lists)), (2, 2, 1))
