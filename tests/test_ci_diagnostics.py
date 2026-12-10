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
    def test_required_name_repeated_three_times_stays_ambiguous(self):
        observations = [job(id=201), job(id=202), job(id=203)]
        verdict = self.diagnose(run(), observations)
        self.assertEqual(verdict["reason"], "REQUIRED_JOB_MISSING_OR_AMBIGUOUS")
        self.assertEqual(verdict["requiredJobIds"], [])

    def test_ambiguity_does_not_skip_later_provenance(self):
        observations = [job(), job(id=202), job("other", id=203, head_sha=OLD)]
        self.assertEqual(self.diagnose(run(), observations)["reason"],
                         "JOB_PROVENANCE_UNCONFIRMED")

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

    def test_job_names_keep_unicode_and_reject_all_ascii_controls(self):
        for suffix in [chr(n) for n in range(32)] + ["\x7f"]:
            with self.subTest(suffix=repr(suffix)), self.assertRaisesRegex(ValueError, "Invalid job identity"):
                self.diagnose(run(), [job("optional" + suffix + "lane"), job(id=202)])
        for label in ("unit / Łódź – α", "  build (arm64)  "):
            with self.subTest(label=label):
                result = diagnose_ci(SHA, run(), [job(label)], required_jobs=[label])
                self.assertEqual(result["state"], "PASS")
        for label in ("", " \u00a0 "):
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "unique required job names"):
                diagnose_ci(SHA, run(), [], required_jobs=[label])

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


class RequiredWorkflowsTests(unittest.TestCase):
    def observation(self, identity=11, run_id=101, **kw):
        return {"run": run(id=run_id, workflow_id=identity),
                "jobs": [job(id=run_id + 100, run_id=run_id)], "jobsComplete": True, **kw}

    def aggregate(self, observations, requirements=None):
        from autopilot.ci_diagnostics import diagnose_required_workflows
        return diagnose_required_workflows(SHA,
            requirements={11: ["unit"], 12: ["unit"]} if requirements is None else requirements,
            observations=observations)

    def test_all_required_workflows_must_pass(self):
        result = self.aggregate({11: self.observation()})
        self.assertFalse(result["allRequiredPassed"])
        self.assertEqual([x["state"] for x in result["workflows"]], ["PASS", "MISSING"])
        self.assertTrue(self.aggregate({11: self.observation(),
            12: self.observation(12, 102)})["allRequiredPassed"])

    def test_wrong_workflow_identity_is_not_success(self):
        result = self.aggregate({11: self.observation(12)}, {11: ["unit"]})
        self.assertFalse(result["allRequiredPassed"])
        self.assertEqual(result["workflows"][0]["reason"], "WORKFLOW_IDENTITY_UNCONFIRMED")

    def test_required_jobs_and_pagination_are_not_optional(self):
        for obs in (self.observation(jobs=[]), self.observation(jobsComplete=False),
                    self.observation(jobs=[job(conclusion="skipped")])):
            self.assertFalse(self.aggregate({11: obs}, {11: ["unit"]})["allRequiredPassed"])
        obs = self.observation()
        del obs["jobsComplete"]
        with self.assertRaises(ValueError):
            self.aggregate({11: obs}, {11: ["unit"]})

    def test_stale_run_or_attempt_is_not_success(self):
        for obs in (self.observation(run=run(workflow_id=11, head_sha=OLD)),
                    self.observation(run=run(workflow_id=11, run_attempt=2))):
            self.assertFalse(self.aggregate({11: obs}, {11: ["unit"]})["allRequiredPassed"])

    def test_invalid_or_duplicate_workflow_requirements_rejected(self):
        for req in ({}, {True: ["unit"]}, {11: []}, {11: ["unit", "unit"]}):
            with self.subTest(req=req), self.assertRaises(ValueError):
                self.aggregate({}, req)
        with self.assertRaises(ValueError):
            self.aggregate({13: self.observation(13)}, {11: ["unit"]})
        with self.assertRaises(ValueError):
            self.aggregate({11: self.observation(), 12: self.observation(12, 101)})

    def test_result_preserves_exact_run_attempt_and_job_ids(self):
        result = self.aggregate({11: self.observation()}, {11: ["unit"]})
        self.assertEqual(result["workflows"][0], {
            "workflowId": 11, "headSha": SHA, "runId": 101, "runAttempt": 1,
            "requiredJobIds": [201], "state": "PASS", "reason": "REQUIRED_JOBS_PASSED"})


class JobPageCompletenessTests(unittest.TestCase):
    def page(self, n, total, ids):
        return {"page": n, "total_count": total,
                "jobs": [job(id=i) for i in ids]}

    def assemble(self, pages, size=2):
        from autopilot.ci_diagnostics import assemble_job_pages
        return assemble_job_pages(pages, page_size=size)

    def test_complete_pages_reassemble_in_numeric_order(self):
        result = self.assemble([self.page(2, 3, [203]), self.page(1, 3, [201, 202])])
        self.assertTrue(result["jobsComplete"])
        self.assertEqual([x["id"] for x in result["jobs"]], [201, 202, 203])

    def test_missing_extra_and_empty_pages(self):
        for pages in ([], [self.page(1, 3, [201, 202])],
                      [self.page(2, 1, [201])],
                      [self.page(1, 1, [201]), self.page(2, 1, [])]):
            with self.subTest(pages=pages):
                self.assertFalse(self.assemble(pages)["jobsComplete"])
        self.assertTrue(self.assemble([self.page(1, 0, [])])["jobsComplete"])

    def test_changing_total_and_wrong_length_are_incomplete(self):
        for pages in ([self.page(1, 3, [201, 202]), self.page(2, 4, [203, 204])],
                      [self.page(1, 3, [201]), self.page(2, 3, [202])]):
            self.assertFalse(self.assemble(pages)["jobsComplete"])

    def test_duplicate_job_on_multiple_pages_is_not_complete(self):
        result = self.assemble([self.page(1, 3, [201, 202]), self.page(2, 3, [202])])
        self.assertEqual(result["reason"], "DUPLICATE_JOB_ACROSS_PAGES")
        self.assertFalse(result["jobsComplete"])

    def test_malformed_page_and_size_are_rejected(self):
        for pages, size in (([self.page(1, 1, [201])], 0),
                            ([self.page(1, 1, [201])], True),
                            ([self.page(1, 1, [201]), self.page(1, 1, [201])], 2),
                            ([self.page(1, -1, [])], 2),
                            ([self.page(1, 3, [201, 202, 203])], 2)):
            with self.subTest(size=size, pages=pages), self.assertRaises(ValueError):
                self.assemble(pages, size)

    def test_malformed_job_page_reports_which_observation_without_echoing_data(self):
        first = self.page(1, 2, [201])
        for bad, expected in (
            ({"not_a_page": "fixture string not for logs"}, "Invalid page observation (observation 2)"),
            ({**self.page(2, 2, [202]), "page": True}, "Invalid page number (page observation 2)"),
            (self.page(2, -1, []), "Invalid job total (page observation 2)"),
            ({**self.page(2, 2, []), "jobs": "fixture string not for logs"}, "Expected job list (page observation 2)"),
            (self.page(1, 2, [202]), "Duplicate page (observations 1 and 2)"),
            (self.page(2, 2, [202, 203]), "Job page exceeds requested size (page observation 2)"),
        ):
            with self.subTest(expected=expected):
                with self.assertRaises(ValueError) as caught:
                    self.assemble([first, bad], 1)
                self.assertEqual(str(caught.exception), expected)

    def test_paged_workflow_evidence_cannot_hide_missing_pages(self):
        from autopilot.ci_diagnostics import diagnose_required_workflows
        def aggregate(pages):
            return diagnose_required_workflows(SHA, requirements={11: ["unit"]},
                observations={11: {"run": run(workflow_id=11), "jobPages": pages,
                                   "pageSize": 1}})
        self.assertFalse(aggregate([self.page(1, 2, [201])])["allRequiredPassed"])
        second = {"page": 2, "total_count": 2,
                  "jobs": [job(name="optional", id=202, conclusion="skipped")]}
        self.assertTrue(aggregate([self.page(1, 2, [201]), second])["allRequiredPassed"])

    def test_mixed_pagination_contract_rejected(self):
        from autopilot.ci_diagnostics import diagnose_required_workflows
        with self.assertRaises(ValueError):
            diagnose_required_workflows(SHA, requirements={11: ["unit"]},
                observations={11: {"run": run(workflow_id=11), "jobPages": [],
                                   "pageSize": 1, "jobsComplete": True}})


class IncompleteInventoryRegressionTests(unittest.TestCase):
    def aggregate(self, pages, **run_fields):
        from autopilot.ci_diagnostics import diagnose_required_workflows
        return diagnose_required_workflows(SHA, requirements={11: ["unit"]},
            observations={11: {"run": run(workflow_id=11, **run_fields),
                               "jobPages": pages, "pageSize": 1}})

    def test_duplicate_across_pages_stays_incomplete_not_exception(self):
        pages = [{"page": n, "total_count": 2, "jobs": [job()]}
                 for n in (1, 2)]
        result = self.aggregate(pages)
        self.assertFalse(result["allRequiredPassed"])
        self.assertEqual(result["workflows"][0]["state"], "INCOMPLETE")
        self.assertEqual(result["workflows"][0]["reason"],
                         "DUPLICATE_JOB_ACROSS_PAGES")

    def test_missing_page_reason_preserved(self):
        result = self.aggregate([{"page": 1, "total_count": 2, "jobs": [job()]}])
        self.assertEqual(result["workflows"][0]["reason"],
                         "JOB_PAGES_MISSING_OR_EXTRA")
        self.assertFalse(result["allRequiredPassed"])

    def test_changed_total_reason_preserved(self):
        result = self.aggregate([
            {"page": 1, "total_count": 2, "jobs": [job()]},
            {"page": 2, "total_count": 3, "jobs": [job(id=202)]}])
        self.assertEqual(result["workflows"][0]["reason"], "JOB_TOTAL_CHANGED")

    def test_no_pages_reason_preserved(self):
        result = self.aggregate([])
        self.assertEqual(result["workflows"][0]["reason"], "NO_JOB_PAGES")

    def test_stale_head_not_overwritten_by_pagination_reason(self):
        result = self.aggregate([], head_sha=OLD)
        self.assertEqual(result["workflows"][0]["reason"], "HEAD_MISMATCH")

    def test_complete_duplicate_inventory_still_rejected(self):
        with self.assertRaises(ValueError):
            diagnose_ci(SHA, run(), [job(), job()], required_jobs=["unit"])

    def test_direct_incomplete_duplicate_inventory_stays_incomplete(self):
        result = diagnose_ci(SHA, run(), [job(), job()], required_jobs=["unit"],
                             jobs_complete=False)
        self.assertEqual(result["state"], "INCOMPLETE")
        self.assertEqual(plan_repair(result)["action"], "INSPECT")

    def test_pending_run_not_overwritten_by_pagination_reason(self):
        result = self.aggregate([], status="queued", conclusion=None)
        self.assertEqual(result["workflows"][0]["reason"], "RUN_PENDING")

class CrossWorkflowJobIdentityTests(unittest.TestCase):
    def observation(self, workflow_id, run_id, rows):
        return {"run": run(id=run_id, workflow_id=workflow_id),
                "jobs": rows, "jobsComplete": True}

    def aggregate(self, first, second):
        from autopilot.ci_diagnostics import diagnose_required_workflows
        return diagnose_required_workflows(SHA,
            requirements={11: ["unit"], 12: ["unit"]},
            observations={11: first, 12: second})

    def test_same_job_id_cannot_be_relabelled_as_another_required_run(self):
        first = self.observation(11, 101, [job(id=201)])
        second = self.observation(12, 102, [job(id=201, run_id=102)])
        with self.assertRaisesRegex(ValueError, "Duplicate job"):
            self.aggregate(first, second)

    def test_optional_job_identity_cannot_be_reused_across_workflows(self):
        first = self.observation(11, 101, [job(id=201),
            job("optional", id=202, conclusion="skipped")])
        second = self.observation(12, 102, [job(id=203, run_id=102),
            job("optional", id=202, run_id=102, conclusion="skipped")])
        with self.assertRaisesRegex(ValueError, "Duplicate job"):
            self.aggregate(first, second)

    def test_distinct_jobs_with_same_name_in_distinct_runs_are_valid(self):
        first = self.observation(11, 101, [job(id=201)])
        second = self.observation(12, 102, [job(id=202, run_id=102)])
        self.assertTrue(self.aggregate(first, second)["allRequiredPassed"])

    def test_paged_observations_cannot_reuse_job_identity(self):
        first = self.observation(11, 101, [job(id=201)])
        second = {"run": run(id=102, workflow_id=12), "pageSize": 100,
                  "jobPages": [{"page": 1, "total_count": 1,
                                "jobs": [job(id=201, run_id=102)]}]}
        with self.assertRaisesRegex(ValueError, "Duplicate job"):
            self.aggregate(first, second)

class StableRunObservationTests(unittest.TestCase):
    def observation(self, **kw):
        first = run(workflow_id=11, updated_at="2026-12-04T10:00:00Z")
        return {"run": first, "runAfter": dict(first),
                "jobPages": [{"page": 1, "total_count": 1, "jobs": [job()]}],
                "pageSize": 100, **kw}

    def aggregate(self, observation):
        from autopilot.ci_diagnostics import diagnose_required_workflows
        return diagnose_required_workflows(SHA,
            requirements={11: ["unit"]}, observations={11: observation})

    def test_stable_run_and_complete_pages_pass(self):
        self.assertTrue(self.aggregate(self.observation())["allRequiredPassed"])

    def test_changed_attempt_status_or_run_id_never_pass(self):
        for changed in ({"run_attempt": 2}, {"id": 102},
                        {"status": "in_progress", "conclusion": None},
                        {"head_sha": OLD}, {"workflow_id": 12},
                        {"updated_at": "2026-12-04T10:01:00Z"}):
            with self.subTest(changed=changed):
                obs = self.observation()
                obs["runAfter"].update(changed)
                result = self.aggregate(obs)
                self.assertFalse(result["allRequiredPassed"])
                self.assertEqual(result["workflows"][0]["reason"],
                                 "RUN_CHANGED_DURING_OBSERVATION")

    def test_equivalent_timestamp_renderings_keep_stable_run(self):
        for same_time in ("2026-12-04T11:00:00+01:00",
                          "2026-12-04T10:00:00.000000+00:00"):
            with self.subTest(same_time=same_time):
                obs = self.observation()
                obs["runAfter"]["updated_at"] = same_time
                self.assertTrue(self.aggregate(obs)["allRequiredPassed"])
        obs = self.observation()
        obs["runAfter"]["updated_at"] = "2026-12-04T10:00:00.000001Z"
        self.assertEqual(self.aggregate(obs)["workflows"][0]["reason"],
                         "RUN_CHANGED_DURING_OBSERVATION")

    def test_stable_pair_parses_each_timestamp_once(self):
        from unittest.mock import patch
        from autopilot.time_budget import _instant
        obs = self.observation()
        obs["runAfter"]["updated_at"] = "2026-12-04T11:00:00+01:00"
        with patch("autopilot.ci_diagnostics._instant", wraps=_instant) as parse:
            self.assertTrue(self.aggregate(obs)["allRequiredPassed"])
        self.assertEqual(parse.call_count, 2)

    def test_equal_valid_timestamp_strings_are_parsed_once(self):
        from unittest.mock import patch
        from autopilot.time_budget import _instant
        obs = self.observation()
        with patch("autopilot.ci_diagnostics._instant", wraps=_instant) as parse:
            self.assertTrue(self.aggregate(obs)["allRequiredPassed"])
        parse.assert_called_once_with(obs["run"]["updated_at"])

    def test_confirmed_run_change_needs_no_timestamp_parsing(self):
        from unittest.mock import patch
        obs = self.observation()
        obs["runAfter"]["run_attempt"] = 2
        with patch("autopilot.ci_diagnostics._instant") as parse:
            result = self.aggregate(obs)
        parse.assert_not_called()
        self.assertEqual(result["workflows"][0]["reason"],
                         "RUN_CHANGED_DURING_OBSERVATION")

    def test_bad_second_snapshot_rejected(self):
        for after in (None, {}, {"id": True}):
            with self.subTest(after=after), self.assertRaises(ValueError):
                self.aggregate(self.observation(runAfter=after))

    def test_stable_snapshot_does_not_override_missing_pages(self):
        obs = self.observation(pageSize=1)
        obs["jobPages"][0]["total_count"] = 2
        self.assertFalse(self.aggregate(obs)["allRequiredPassed"])

    def test_legacy_observation_remains_compatible(self):
        obs = self.observation()
        del obs["runAfter"]
        self.assertTrue(self.aggregate(obs)["allRequiredPassed"])

    def test_stable_pair_preserves_exact_missing_page_reason(self):
        obs = self.observation(pageSize=1)
        obs["jobPages"][0]["total_count"] = 2
        result = self.aggregate(obs)
        self.assertEqual(result["workflows"][0]["reason"],
                         "JOB_PAGES_MISSING_OR_EXTRA")

    def test_stable_pair_preserves_duplicate_page_job_reason(self):
        obs = self.observation(pageSize=1)
        obs["jobPages"] = [{"page": n, "total_count": 2, "jobs": [job()]}
                           for n in (1, 2)]
        result = self.aggregate(obs)
        self.assertEqual(result["workflows"][0]["reason"],
                         "DUPLICATE_JOB_ACROSS_PAGES")
        self.assertFalse(result["allRequiredPassed"])

    def test_equal_missing_timestamps_do_not_prove_stability(self):
        obs = self.observation()
        del obs["run"]["updated_at"]
        del obs["runAfter"]["updated_at"]
        result = self.aggregate(obs)
        self.assertFalse(result["allRequiredPassed"])
        self.assertEqual(result["workflows"][0]["reason"],
                         "RUN_SNAPSHOT_TIMESTAMP_UNCONFIRMED")

    def test_equal_invalid_timestamps_do_not_prove_stability(self):
        for value in (None, "", " ", 42, True, "bad\nvalue", "bad\x7f",
                      "not-a-timestamp", "2026-02-30T00:00:00Z",
                      "2026-12-04T10:00:00", "2026-12-04T10:00:00+99:00"):
            with self.subTest(value=value):
                obs = self.observation()
                obs["run"]["updated_at"] = value
                obs["runAfter"]["updated_at"] = value
                result = self.aggregate(obs)
                self.assertEqual(result["workflows"][0]["reason"],
                                 "RUN_SNAPSHOT_TIMESTAMP_UNCONFIRMED")
                self.assertFalse(result["allRequiredPassed"])

    def test_changed_attempt_with_missing_timestamps_still_reports_race(self):
        obs = self.observation()
        del obs["run"]["updated_at"]
        del obs["runAfter"]["updated_at"]
        obs["runAfter"]["run_attempt"] = 2
        self.assertEqual(self.aggregate(obs)["workflows"][0]["reason"],
                         "RUN_CHANGED_DURING_OBSERVATION")


class StartupFailureTests(unittest.TestCase):
    def test_complete_empty_startup_failure_is_not_code_failure(self):
        for cause in (None, "TEST_FAILURE", "BUILD_FAILURE"):
            with self.subTest(cause=cause):
                result=diagnose_ci(SHA,run(conclusion="startup_failure"),[],
                                   required_jobs=["unit"],failure_cause=cause)
                self.assertEqual(result["state"],"UNKNOWN_FAILURE")
                self.assertEqual(result["reason"],"STARTUP_FAILED_BEFORE_JOBS")
                self.assertEqual(plan_repair(result,authorized=True)["action"],"INSPECT")
                self.assertEqual(result["requiredJobIds"],[])

    def test_infrastructure_cause_requires_observation(self):
        result=diagnose_ci(SHA,run(conclusion="startup_failure"),[],
                           required_jobs=["unit"],failure_cause="INFRASTRUCTURE")
        self.assertEqual(result["state"],"INFRA_FAILURE")
        self.assertEqual(plan_repair(result,authorized=True)["action"],"RETRY_CI")

    def test_incomplete_listing_or_other_failure_is_not_startup_evidence(self):
        for outcome,complete in (("startup_failure",False),("failure",True),("success",True)):
            result=diagnose_ci(SHA,run(conclusion=outcome),[],required_jobs=["unit"],jobs_complete=complete)
            self.assertEqual(result["state"],"INCOMPLETE")


class CodeRepairBudgetTests(unittest.TestCase):
    def test_code_repair_never_admits_fourth_attempt(self):
        for retries in (0,1,2):
            with self.subTest(retries=retries):
                self.assertEqual(plan_repair(failed(),authorized=True,
                    reproduced=True,scope_confirmed=True,retries=retries)["action"],"FIX_CODE")
        for retries in (3,4,100):
            for reproduced in (True,False):
                with self.subTest(retries=retries,reproduced=reproduced):
                    self.assertEqual(plan_repair(failed(),authorized=True,
                        reproduced=reproduced,scope_confirmed=True,retries=retries)["action"],
                        "REVIEW_BLOCKER")

    def test_exhausted_repair_preserves_read_only_acceptance_and_inspection(self):
        self.assertEqual(plan_repair({"state":"PASS"},retries=3)["action"],"VERIFY_ACCEPTANCE")
        self.assertEqual(plan_repair({"state":"UNKNOWN_FAILURE"},retries=3)["action"],"INSPECT")
        self.assertEqual(plan_repair(failed(),authorized=False,retries=3)["action"],"BLOCKED")


class OptionalJobEvidenceTests(unittest.TestCase):
    def test_completed_optional_jobs_leave_only_required_identities_in_requested_order(self):
        rows = [job("lint", id=401), job("unit", id=402)]
        rows += [job("matrix-" + str(i), id=500 + i) for i in range(250)]
        result = diagnose_ci(SHA, run(), rows, required_jobs=["unit", "lint"])
        self.assertEqual(result["state"], "PASS")
        self.assertEqual(result["requiredJobIds"], [402, 401])

    def test_optional_job_provenance_and_terminal_evidence_remain_required(self):
        cases = [
            (job("extra", id=202, status="queued", conclusion=None), "INCONSISTENT_JOB_OBSERVATIONS"),
            (job("extra", id=202, run_id=99), "JOB_PROVENANCE_UNCONFIRMED"),
        ]
        for row, reason in cases:
            with self.subTest(reason=reason):
                result = diagnose_ci(SHA, run(), [job(), row], required_jobs=["unit"])
                self.assertEqual((result["state"], result["reason"]), ("INCOMPLETE", reason))


class JobRowLocationTests(unittest.TestCase):
    def test_bad_job_shape_or_id_identifies_requested_page_and_row(self):
        from autopilot.ci_diagnostics import assemble_job_pages
        for value, kind in (
            ("redacted-marker", "Expected job observation"),
            ({}, "Invalid job id"),
            ({"id": True}, "Invalid job id"),
            ({"id": "redacted-marker"}, "Invalid job id"),
        ):
            with self.subTest(kind=kind, value=value):
                observations = [
                    {"page": 2, "total_count": 4, "jobs": [{"id": 3}, value]},
                    {"page": 1, "total_count": 4, "jobs": [{"id": 1}, {"id": 2}]},
                ]
                with self.assertRaisesRegex(ValueError, rf"^{kind} \(page 2, row 2\)$"):
                    assemble_job_pages(observations, page_size=2)
                observations[0]["jobs"][1] = {"id": 4}
                result = assemble_job_pages(observations, page_size=2)
                self.assertEqual(result["reason"], "JOB_PAGES_COMPLETE")
                self.assertEqual([j["id"] for j in result["jobs"]], [1, 2, 3, 4])
