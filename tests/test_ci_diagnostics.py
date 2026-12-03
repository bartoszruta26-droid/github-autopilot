"""CI diagnosis and bounded repair decisions from independently observed facts."""
import unittest
from autopilot.ci_diagnostics import diagnose_ci, plan_repair

SHA="a"*40
OLD="b"*40
def run(**kw):
    return {"id":101,"head_sha":SHA,"run_attempt":1,"status":"completed","conclusion":"success",**kw}
def job(name="unit", **kw):
    return {"id":201,"name":name,"status":"completed","conclusion":"success",
            "run_id":101,"run_attempt":1,"head_sha":SHA,**kw}
def failed(cause="TEST_FAILURE"):
    return diagnose_ci(SHA,run(conclusion="failure"),[job(conclusion="failure")],
                       required_jobs=["unit"],failure_cause=cause)

class DiagnosticsTests(unittest.TestCase):
    def diagnose(self, r=None, jobs=(), **kw):
        return diagnose_ci(SHA,r,jobs,required_jobs=["unit"],**kw)
    def test_missing_run(self):
        self.assertEqual(self.diagnose()["state"],"MISSING")
    def test_stale_success_rejected(self):
        self.assertEqual(self.diagnose(run(head_sha=OLD),[job()])["state"],"STALE")
    def test_queued_is_not_pass(self):
        self.assertEqual(self.diagnose(run(status="queued",conclusion=None))["state"],"WAITING")
    def test_completed_success_requires_named_job(self):
        self.assertEqual(self.diagnose(run(),[])["state"],"INCOMPLETE")
    def test_pass_requires_completed_success(self):
        self.assertEqual(self.diagnose(run(),[job()])["state"],"PASS")
    def test_skipped_required_job_not_pass(self):
        self.assertEqual(self.diagnose(run(),[job(conclusion="skipped")])["state"],"INCOMPLETE")
    def test_duplicate_job_name_is_ambiguous(self):
        self.assertEqual(self.diagnose(run(),[job(),job(id=202)])["state"],"INCOMPLETE")
    def test_incomplete_listing_not_pass(self):
        self.assertEqual(self.diagnose(run(),[job()],jobs_complete=False)["state"],"INCOMPLETE")
    def test_failure_not_assumed_regression(self):
        self.assertEqual(self.diagnose(run(conclusion="failure"),[job(conclusion="failure")])["state"],"UNKNOWN_FAILURE")
    def test_test_failure_with_evidence(self):
        self.assertEqual(failed()["state"],"CODE_FAILURE")
    def test_infrastructure_failure_not_code(self):
        self.assertEqual(failed("INFRASTRUCTURE")["state"],"INFRA_FAILURE")
    def test_cancelled_not_pass_or_code_failure(self):
        self.assertEqual(self.diagnose(run(conclusion="cancelled"),[job(conclusion="cancelled")])["state"],"INTERRUPTED")
    def test_contradictory_success_and_failure(self):
        self.assertEqual(self.diagnose(run(),[job(conclusion="failure")])["state"],"INCOMPLETE")
    def test_invalid_or_empty_requirements(self):
        for req in ([],["unit","unit"],"unit"):
            with self.subTest(req=req),self.assertRaises(ValueError):
                diagnose_ci(SHA,run(),[job()],required_jobs=req)
    def test_diagnosis_provenance(self):
        d=self.diagnose(run(),[job()])
        self.assertEqual((d["headSha"],d["runId"],d["runAttempt"],d["requiredJobIds"]),(SHA,101,1,[201]))

    def test_job_from_different_run_rejected(self):
        self.assertEqual(self.diagnose(run(),[job(run_id=999)])["state"],"INCOMPLETE")

    def test_job_from_old_attempt_rejected(self):
        self.assertEqual(self.diagnose(run(run_attempt=2),[job(run_attempt=1)])["state"],"INCOMPLETE")

    def test_job_from_different_head_rejected(self):
        self.assertEqual(self.diagnose(run(),[job(head_sha=OLD)])["state"],"INCOMPLETE")

    def test_missing_job_provenance_not_pass(self):
        j=job()
        del j["run_id"]
        self.assertEqual(self.diagnose(run(),[j])["state"],"INCOMPLETE")

    def test_job_with_matching_new_attempt(self):
        self.assertEqual(self.diagnose(run(run_attempt=2),[job(run_attempt=2)])["state"],"PASS")

class RepairTests(unittest.TestCase):
    def test_stale_or_missing_ci_observe(self):
        for state in ("STALE","MISSING","INCOMPLETE","UNKNOWN_FAILURE"):
            self.assertEqual(plan_repair({"state":state},authorized=True)["action"],"INSPECT")
    def test_waiting_preserves_verify(self):
        self.assertEqual(plan_repair({"state":"WAITING"},authorized=True)["action"],"WAIT_VERIFY")
    def test_pass_verify_not_mark_done(self):
        self.assertEqual(plan_repair({"state":"PASS"},authorized=True)["action"],"VERIFY_ACCEPTANCE")
    def test_code_fix_requires_reproduction_and_scope(self):
        d=failed()
        self.assertEqual(plan_repair(d,authorized=True)["action"],"REPRODUCE")
        self.assertEqual(plan_repair(d,authorized=True,reproduced=True,scope_confirmed=True)["action"],"FIX_CODE")
    def test_repair_not_authorized(self):
        self.assertEqual(plan_repair(failed(),authorized=False,reproduced=True,scope_confirmed=True)["action"],"BLOCKED")
    def test_infra_retry_bounded_and_authorized(self):
        d=failed("INFRASTRUCTURE")
        self.assertEqual(plan_repair(d,authorized=True,retries=1)["action"],"RETRY_CI")
        self.assertEqual(plan_repair(d,authorized=True,retries=2)["action"],"REVIEW_BLOCKER")
    def test_interrupted_not_blind_retry(self):
        self.assertEqual(plan_repair({"state":"INTERRUPTED"},authorized=True)["action"],"INSPECT")
    def test_no_progress_changes_strategy(self):
        self.assertEqual(plan_repair(failed(),authorized=True,reproduced=True,scope_confirmed=True,no_progress=3)["action"],"CHANGE_STRATEGY")
    def test_no_scope_no_fix(self):
        self.assertEqual(plan_repair(failed(),authorized=True,reproduced=True)["action"],"REVIEW_SCOPE")
    def test_invalid_observations(self):
        for kw in (dict(authorized=1),dict(authorized=True,retries=-1),dict(authorized=True,no_progress=True)):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                plan_repair(failed(),**kw)


class LegacyDiagnosticsRegressionTests(unittest.TestCase):
    def test_interrupted_run_without_jobs_is_not_a_code_failure(self):
        for outcome in ("cancelled", "timed_out", "stale"):
            with self.subTest(outcome=outcome):
                self.assertEqual(diagnose_ci(SHA, run(conclusion=outcome), [],
                    required_jobs=["unit"])["state"], "INTERRUPTED")

    def test_malformed_observations_fail_with_value_error(self):
        for value in ([], {}, 1, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    diagnose_ci(SHA, run(status=value), [], required_jobs=["unit"])
                with self.assertRaises(ValueError):
                    diagnose_ci(SHA, run(conclusion=value), [], required_jobs=["unit"])
                with self.assertRaises(ValueError):
                    diagnose_ci(SHA, run(), [], required_jobs=["unit"], failure_cause=value)
                with self.assertRaises(ValueError):
                    plan_repair({"state": value})
