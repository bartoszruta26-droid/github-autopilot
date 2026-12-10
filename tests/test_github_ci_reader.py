"""GitHub Actions reader: controlled transport, exact scope and attempt."""
import unittest
from unittest.mock import patch
import autopilot.github_ci_reader as reader_module
from urllib.parse import urlsplit, parse_qs
from autopilot.github_ci_reader import GitHubCIReader
from autopilot.ci_diagnostics import assemble_job_pages, diagnose_required_workflows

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

    def test_inventory_page_diagnostics_distinguish_duplicates_and_changed_count(self):
        for key, duplicate in (
            ("jobs", "DUPLICATE_JOB_ACROSS_PAGES"),
            ("workflow_runs", "DUPLICATE_RUN_ACROSS_PAGES"),
        ):
            for changed in (False, True):
                with self.subTest(key=key, changed=changed):
                    def get(path, params):
                        if params["page"] == 1:
                            return {"total_count": 101, key: [{"id": i} for i in range(1, 101)]}
                        # A shortened page can accompany a changed reported total.
                        if changed:
                            return {"total_count": 102, key: [{"id": 101}]}
                        return {"total_count": 101, key: [{"id": 100}]}

                    reason = "CI inventory changed" if changed else duplicate
                    with self.assertRaisesRegex(ValueError, reason):
                        self.reader._pages(get, "/fixture", key, {})

    def test_duplicate_inventory_identity_reports_whether_page_is_repeated(self):
        for key, kind in (("jobs", "JOB"), ("workflow_runs", "RUN")):
            for within_page in (True, False):
                with self.subTest(key=key, within_page=within_page):
                    def get(path, params):
                        if within_page:
                            return {"total_count": 2, key: [{"id": 13}, {"id": 13}]}
                        if params["page"] == 1:
                            return {"total_count": 101, key: [{"id": i} for i in range(1, 101)]}
                        return {"total_count": 101, key: [{"id": 13}]}

                    part = "ON_PAGE" if within_page else "ACROSS_PAGES"
                    last = 1 if within_page else 2
                    with self.assertRaisesRegex(
                        ValueError, rf"DUPLICATE_{kind}_{part} \(first page 1, observed page {last}\)"
                    ):
                        self.reader._pages(get, "/fixture", key, {})

    def test_inventory_read_errors_report_page_and_counts_without_payload(self):
        for key in ("jobs", "workflow_runs"):
            for bad, message in (
                ({"total_count": 102, key: []},
                 "CI inventory changed (page 2, first count 101, observed count 102)"),
                ({"total_count": 101, key: []},
                 "Incomplete CI inventory page 2: expected 1 rows, observed 0"),
                ({"total_count": 101, key: {"ignored": "private marker"}},
                 "Incomplete CI inventory page 2: rows are not a list"),
            ):
                with self.subTest(key=key, message=message):
                    def get(path, params):
                        if params["page"] == 1:
                            return {"total_count": 101, key: [{"id": i} for i in range(1, 101)]}
                        return bad

                    with self.assertRaises(ValueError) as raised:
                        self.reader._pages(get, "/fixture", key, {})
                    self.assertEqual(str(raised.exception), message)

    def test_bad_inventory_row_reports_location_without_echoing_payload(self):
        for key, kind in (("jobs", "JOB"), ("workflow_runs", "RUN")):
            for row, defect in (("private marker", "not an object"),
                               ({"id": "private marker"}, "invalid id"),
                               ({"id": True}, "invalid id")):
                with self.subTest(key=key, defect=defect):
                    def get(path, params):
                        if params["page"] == 1:
                            return {"total_count": 102, key: [{"id": i} for i in range(1, 101)]}
                        return {"total_count": 102, key: [{"id": 101}, row]}

                    with self.assertRaises(ValueError) as error:
                        self.reader._pages(get, "/fixture", key, {})
                    self.assertEqual(str(error.exception),
                                     f"Invalid CI inventory {kind} (page 2, row 2): {defect}")

    def test_inventory_workflow_identifier_must_be_an_integer(self):
        for workflow, wrong in ((11, 11.0), (1, True), (11, "11")):
            with self.subTest(workflow=workflow, wrong=wrong):
                paths = []

                def source(url, timeout):
                    path = urlsplit(url).path
                    paths.append(path)
                    if path.endswith(f"/workflows/{workflow}/runs"):
                        return {"total_count": 1, "workflow_runs": [
                            {**self.run, "workflow_id": wrong}
                        ]}
                    raise AssertionError(f"Unexpected follow-up read: {path}")

                reader = GitHubCIReader(repo=REPO, ref=REF, requirements={workflow: ["unit"]},
                                        event="push", get_json=source)
                with self.assertRaisesRegex(ValueError, "exact source scope"):
                    reader.observe(REPO, REF, SHA, 10)
                self.assertEqual(len(paths), 1)

    def test_unsorted_inventory_checks_all_rows_before_reading_latest_run(self):
        older={**self.run, "id":122, "run_number":6}
        newest={**self.run, "id":124, "run_number":8, "run_attempt":1}
        rows=[newest, self.run, older]

        def get(url, timeout):
            self.calls.append(url)
            path=urlsplit(url).path
            if path.endswith("/workflows/11/runs"):
                return {"total_count":len(rows), "workflow_runs":[dict(row) for row in rows]}
            if path.endswith("/runs/124/attempts/1/jobs"):
                return {"total_count":1, "jobs":[{**self.job, "run_id":124, "run_attempt":1}]}
            if path.endswith("/runs/124"):
                return dict(newest)
            raise AssertionError(path)

        self.reader.get_json=get
        obs=self.reader.observe(REPO,REF,SHA,10)
        self.assertEqual(obs[11]["run"]["id"],124)
        self.assertTrue(diagnose_required_workflows(
            SHA,requirements={11:["unit"]},observations=obs
        )["allRequiredPassed"])
        for last, message in (({**older,"run_number":8}, r"Ambiguous workflow run number \(inventory rows 1 and 3\)"),
                              ({**older,"run_number":self.run["run_number"]}, r"Ambiguous workflow run number \(inventory rows 2 and 3\)"),
                              ({**older,"workflow_id":12}, "exact source scope")):
            with self.subTest(message=message):
                rows[-1]=last
                self.calls.clear()
                with self.assertRaisesRegex(ValueError,message):
                    self.reader.observe(REPO,REF,SHA,10)
                self.assertEqual(len(self.calls),1)

    def test_workflow_inventory_snapshots_reused_rows_between_pages(self):
        shared = dict(self.run)
        shared["repository"] = dict(self.run["repository"])
        shared["head_repository"] = dict(self.run["head_repository"])
        shared_list = []
        shared_page = {"total_count": 101, "workflow_runs": shared_list}
        newest = {**self.run, "run_number": 101}
        pages_read = []

        def get(url, timeout):
            req = urlsplit(url)
            if req.path.endswith("/workflows/11/runs"):
                page = parse_qs(req.query)["page"][0]
                pages_read.append(page)
                shared_list.clear()
                if page == "1":
                    shared.update(id=123, run_number=101)
                    shared_list.extend({**self.run, "id": 1000 + n, "run_number": n}
                                       for n in range(1, 100))
                    shared_list.append(shared)
                else:
                    shared.update(id=2000, run_number=100)
                    shared_list.append(shared)
                return shared_page
            if req.path.endswith("/runs/123"):
                return dict(newest)
            return self.get(url, timeout)

        self.reader.get_json = get
        observations = self.reader.observe(REPO, REF, SHA, 10)
        self.assertEqual(pages_read, ["1", "2", "1", "2"])
        self.assertEqual(observations[11]["run"]["id"], 123)
        self.assertTrue(diagnose_required_workflows(
            SHA, requirements={11: ["unit"]}, observations=observations
        )["allRequiredPassed"])

    def test_selected_inventory_rows_are_not_copied_twice(self):
        with patch.object(reader_module, "_snapshot_run",
                          wraps=reader_module._snapshot_run) as snapshot:
            observations=self.reader.observe(REPO,REF,SHA,10)
        # One row in each inventory read and two separate detail responses.
        self.assertEqual(snapshot.call_count,4)
        self.assertTrue(diagnose_required_workflows(
            SHA,requirements={11:["unit"]},observations=observations
        )["allRequiredPassed"])
        observations[11]["run"]["repository"]["full_name"]="other/project"
        self.assertEqual(observations[11]["runAfter"]["repository"]["full_name"],REPO)
        self.assertEqual(self.run["repository"]["full_name"],REPO)

    def test_reader_keeps_job_pages_for_independent_diagnosis_without_flattening(self):
        with patch.object(reader_module, "assemble_job_pages", create=True,
                          wraps=assemble_job_pages) as reader_assemble:
            obs=self.reader.observe(REPO,REF,SHA,10)
            reader_assemble.assert_not_called()
        self.assertEqual(obs[11]["jobPages"],[
            {"page":1,"total_count":1,"jobs":[self.job]}])
        with patch("autopilot.ci_diagnostics.assemble_job_pages",
                   wraps=assemble_job_pages) as diagnose_assemble:
            result=diagnose_required_workflows(
                SHA,requirements={11:["unit"]},observations=obs)
            diagnose_assemble.assert_called_once()
        self.assertTrue(result["allRequiredPassed"])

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
    def test_bad_inventory_totals_identify_scope_without_payload(self):
        for kind, key in (("RUN", "workflow_runs"), ("JOB", "jobs")):
            for total, reason in (
                (None, "invalid total_count"),
                (True, "invalid total_count"),
                (-1, "invalid total_count"),
                ("private marker", "invalid total_count"),
                (1001, "total_count exceeds limit 1000"),
            ):
                with self.subTest(kind=kind, total=total):
                    def get(path, params):
                        if params["page"] == 1:
                            return {"total_count": 101, key: [
                                {"id": i} for i in range(1, 101)]}
                        return {"total_count": total, key: []}

                    with self.assertRaises(ValueError) as error:
                        self.reader._pages(get, "/synthetic", key, {})
                    self.assertEqual(str(error.exception),
                                     f"{'Unbounded' if total == 1001 else 'Invalid'} "
                                     f"CI inventory {kind} (page 2): {reason}")
                    self.assertNotIn("private marker", str(error.exception))

    def test_unbounded_inventory_refused(self):
        original=self.reader.get_json
        def excessive(url,timeout):
            if "/workflows/" in url:
                return {"total_count":1001,"workflow_runs":[]}
            return original(url,timeout)
        self.reader.get_json=excessive
        with self.assertRaises(ValueError):
            self.reader.observe(REPO,REF,SHA,10)

    def test_equivalent_update_timestamp_formats_keep_read_only_evidence(self):
        original = self.reader.get_json
        def reformatted(url, timeout):
            result = original(url, timeout)
            if urlsplit(url).path.endswith("/runs/123"):
                result["updated_at"] = "2026-12-05T08:00:00.000000+01:00"
            return result
        self.reader.get_json = reformatted
        with patch.object(reader_module, "_instant", wraps=reader_module._instant) as parse:
            obs = self.reader.observe(REPO, REF, SHA, 10)
        self.assertEqual(parse.call_count, 2)
        self.assertCountEqual([call.args[0] for call in parse.call_args_list],
                              ["2026-12-05T07:00:00Z", "2026-12-05T08:00:00.000000+01:00"])
        result = diagnose_required_workflows(SHA, requirements={11: ["unit"]}, observations=obs)
        self.assertTrue(result["allRequiredPassed"])
        self.assertTrue(any("/attempts/2/jobs?" in x for x in self.calls))

    def test_changed_update_timestamp_does_not_confirm_evidence(self):
        original = self.reader.get_json
        def changed(url, timeout):
            result = original(url, timeout)
            if urlsplit(url).path.endswith("/runs/123"):
                result["updated_at"] = "2026-12-05T08:00:00.000001+01:00"
            return result
        self.reader.get_json = changed
        self.assertEqual(self.reader.observe(REPO, REF, SHA, 10), {})

    def test_reused_transport_run_object_cannot_rewrite_prior_evidence(self):
        original = self.reader.get_json
        detail_reads = 0

        def reused(url, timeout):
            nonlocal detail_reads
            path = urlsplit(url).path
            if path.endswith("/workflows/11/runs"):
                return {"total_count": 1, "workflow_runs": [self.run]}
            if path.endswith("/runs/123"):
                detail_reads += 1
                if detail_reads == 2:
                    self.run["updated_at"] = "2026-12-05T07:01:00Z"
                return self.run
            return original(url, timeout)

        self.reader.get_json = reused
        obs = self.reader.observe(REPO, REF, SHA, 10)
        self.assertEqual(detail_reads, 2)
        self.assertEqual(obs[11]["run"]["updated_at"], "2026-12-05T07:00:00Z")
        self.assertEqual(obs[11]["runAfter"]["updated_at"], "2026-12-05T07:01:00Z")
        result = diagnose_required_workflows(SHA, requirements={11: ["unit"]}, observations=obs)
        self.assertFalse(result["allRequiredPassed"])
        self.assertEqual(result["workflows"][0]["state"], "INCOMPLETE")
        self.assertEqual(result["workflows"][0]["reason"], "RUN_CHANGED_DURING_OBSERVATION")

    def test_job_status_remains_the_value_observed_in_its_page(self):
        original = self.reader.get_json
        detail_reads = 0
        self.job["conclusion"] = "failure"

        def reused_job(url, timeout):
            nonlocal detail_reads
            path = urlsplit(url).path
            if path.endswith("/runs/123/attempts/2/jobs"):
                return {"total_count": 1, "jobs": [self.job]}
            if path.endswith("/runs/123"):
                detail_reads += 1
                if detail_reads == 2:
                    self.job["conclusion"] = "success"
            return original(url, timeout)

        self.reader.get_json = reused_job
        obs = self.reader.observe(REPO, REF, SHA, 10)
        self.assertEqual(detail_reads, 2)
        self.assertEqual(obs[11]["jobPages"][0]["jobs"][0]["conclusion"], "failure")
        result = diagnose_required_workflows(SHA, requirements={11: ["unit"]}, observations=obs)
        self.assertFalse(result["allRequiredPassed"])
        self.assertEqual(result["workflows"][0]["reason"], "REQUIRED_JOB_NOT_SUCCESSFUL")

    def test_ref_without_a_commit_object_uses_controlled_read_error(self):
        original = self.reader.get_json
        def incomplete(url, timeout):
            result = original(url, timeout)
            if "/git/ref/heads/" in url:
                result["object"] = None
            return result
        self.reader.get_json = incomplete
        with self.assertRaisesRegex(ValueError, "Unconfirmed branch reference"):
            self.reader.read_ref(REPO, REF, 10)
        self.assertFalse(any("/git/commits/" in url for url in self.calls))

    def test_commit_without_tree_uses_controlled_read_error(self):
        original = self.reader.get_json
        def incomplete(url, timeout):
            result = original(url, timeout)
            if "/git/commits/" in url:
                result["tree"] = None
            return result
        self.reader.get_json = incomplete
        with self.assertRaisesRegex(ValueError, "Unconfirmed commit tree"):
            self.reader.read_ref(REPO, REF, 10)

    def test_run_without_repository_metadata_uses_controlled_read_error(self):
        for key in ("repository", "head_repository"):
            with self.subTest(key=key):
                original = self.run[key]
                self.run[key] = None
                try:
                    with self.assertRaisesRegex(ValueError, "Workflow outside exact source scope"):
                        self.reader.observe(REPO, REF, SHA, 10)
                    self.assertFalse(any("/attempts/" in url for url in self.calls))
                finally:
                    self.run[key] = original

    def _multipage_job_inventory(self, *, changed_total=False):
        original = self.reader.get_json

        def paginated(url, timeout):
            request = urlsplit(url)
            if not request.path.endswith("/runs/123/attempts/2/jobs"):
                return original(url, timeout)
            self.calls.append(url)
            query = parse_qs(request.query)
            self.assertEqual(query["per_page"], ["100"])
            if query["page"] == ["1"]:
                jobs = [dict(self.job, id=1000 + i, name=f"matrix-{i}")
                        for i in range(100)]
                return {"total_count": 101, "jobs": jobs}
            self.assertEqual(query["page"], ["2"])
            if changed_total:
                return {"total_count": 102, "jobs": [
                    dict(self.job), dict(self.job, id=2000, name="matrix-extra")]}
            return {"total_count": 101, "jobs": [dict(self.job)]}

        self.reader.get_json = paginated

    def test_required_job_on_second_page_is_verified(self):
        self._multipage_job_inventory()
        observations = self.reader.observe(REPO, REF, SHA, 10)
        result = diagnose_required_workflows(
            SHA, requirements={11: ["unit"]}, observations=observations)
        self.assertTrue(result["allRequiredPassed"])
        self.assertEqual(result["workflows"][0]["requiredJobIds"], [222])
        self.assertEqual([x["page"] for x in observations[11]["jobPages"]], [1, 2])

    def test_changed_job_count_between_pages_is_not_verified(self):
        self._multipage_job_inventory(changed_total=True)
        with self.assertRaisesRegex(ValueError, "CI inventory changed"):
            self.reader.observe(REPO, REF, SHA, 10)

    def test_incomplete_run_details_do_not_confirm_ci(self):
        original = self.reader.get_json
        for field in ("run_number", "head_branch", "event", "repository", "head_repository"):
            for detail_to_change in (1, 2):
                with self.subTest(field=field, detail=detail_to_change):
                    details = 0

                    def incomplete(url, timeout):
                        nonlocal details
                        result = original(url, timeout)
                        if urlsplit(url).path.endswith("/runs/123"):
                            details += 1
                            if details == detail_to_change:
                                del result[field]
                        return result

                    self.reader.get_json = incomplete
                    self.assertEqual(self.reader.observe(REPO, REF, SHA, 10), {})

    def test_details_may_include_additional_repo_metadata(self):
        original = self.reader.get_json

        def enriched(url, timeout):
            result = original(url, timeout)
            if urlsplit(url).path.endswith("/runs/123"):
                result["repository"] = dict(result["repository"], id=101)
                result["head_repository"] = dict(result["head_repository"], private=True)
            return result

        self.reader.get_json = enriched
        obs = self.reader.observe(REPO, REF, SHA, 10)
        result = diagnose_required_workflows(
            SHA, requirements={11: ["unit"]}, observations=obs)
        self.assertTrue(result["allRequiredPassed"])

    def test_confirmed_change_during_jobs_read_is_not_reported_as_missing(self):
        original = self.reader.get_json

        def changed(url, timeout):
            result = original(url, timeout)
            if "/attempts/2/jobs" in url:
                self.run.update(run_attempt=3, status="queued", conclusion=None,
                                updated_at="2026-12-05T07:01:00Z")
            return result

        self.reader.get_json = changed
        observed = self.reader.observe(REPO, REF, SHA, 10)
        result = diagnose_required_workflows(SHA, requirements={11: ["unit"]},
                                             observations=observed)
        self.assertFalse(result["allRequiredPassed"])
        row = result["workflows"][0]
        self.assertEqual(row["reason"], "RUN_CHANGED_DURING_OBSERVATION")
        self.assertEqual(row["requiredJobIds"], [])

    def test_incomplete_reread_is_not_reported_as_a_confirmed_change(self):
        original = self.reader.get_json
        detail_reads = 0

        def incomplete(url, timeout):
            nonlocal detail_reads
            result = original(url, timeout)
            if urlsplit(url).path.endswith("/runs/123"):
                detail_reads += 1
                if detail_reads == 2:
                    result.pop("event")
                    result["run_attempt"] = 3
            return result

        self.reader.get_json = incomplete
        self.assertEqual(self.reader.observe(REPO, REF, SHA, 10), {})

    def test_bad_run_number_and_attempt_have_distinct_safe_diagnostics(self):
        for field, label in (("run_number", "number"), ("run_attempt", "attempt")):
            for bad in (None, 0, True, "private marker"):
                with self.subTest(field=field, bad=bad):
                    rows = [dict(self.run), dict(self.run, id=124, run_number=2)]
                    rows[1][field] = bad
                    def inventory(url, timeout):
                        self.assertIn("/workflows/", url)
                        return {"total_count": 2, "workflow_runs": rows}
                    self.reader.get_json = inventory
                    with self.assertRaises(ValueError) as error:
                        self.reader.observe(REPO, REF, SHA, 10)
                    self.assertEqual(str(error.exception),
                                     f"Invalid workflow run {label} (inventory row 2)")

    def test_inventory_scope_mismatch_identifies_only_the_field_and_row(self):
        for field in ("workflow_id", "head_sha", "head_branch", "event",
                      "head_repository", "repository"):
            with self.subTest(field=field):
                rows = [dict(self.run), dict(self.run, id=124, run_number=8)]
                value = "synthetic-unreported-value"
                rows[1][field] = {"full_name": value} if field.endswith("repository") else value

                def inventory(url, timeout):
                    self.assertIn("/workflows/", urlsplit(url).path)
                    return {"total_count": 2, "workflow_runs": rows}

                self.reader.get_json = inventory
                with self.assertRaises(ValueError) as error:
                    self.reader.observe(REPO, REF, SHA, 10)
                self.assertEqual(str(error.exception),
                                 f"Workflow outside exact source scope (inventory row 2, field {field})")
