import copy
import hashlib
import io
import json
import unittest
import zipfile
from unittest.mock import patch
from publication.github_release import (REPO, WORKFLOW, validate_request, validate_ci,
    verify_package, release_files, check_release, publish, sha256)

SHA="a"*40
TREE="b"*40
def packed(files):
    o=io.BytesIO()
    with zipfile.ZipFile(o,"w") as z:
        for name,data in files.items():z.writestr(name,data)
    return o.getvalue()
def fixture():
    version="0.39.5-7"
    m=dict(name="github-autopilot",version=version)
    files={"plugin.json":json.dumps(dict(m,extensions={"com.openai":{"interface":{}}})).encode(),
           ".codex-plugin/plugin.json":json.dumps(dict(m,interface={})).encode(),
           "skills/test/SKILL.md":b"test"}
    inner=packed(files)
    r=dict(schemaVersion=1,repository=REPO,version=version,sourceSha=SHA,sourceTree=TREE,
           runId=10,runAttempt=1,artifactId=20,artifactSha256="0"*64,zipSha256=sha256(inner),
           publicDistributionAuthorized=True)
    p=dict(headSha=SHA,treeSha=TREE,runId=10,runAttempt=1,job="verify")
    receipt=dict(status="PACKAGE_VERIFIED",version=version,sha256=sha256(inner),files=len(files),
                 fileSha256={n:sha256(d) for n,d in files.items()})
    outerfiles={"source-provenance.json":json.dumps(p),"private-package.json":json.dumps(receipt),
                "github-autopilot-private.zip":inner}
    outer=packed(outerfiles);r["artifactSha256"]=sha256(outer)
    return r,inner,outer,outerfiles
def observations(r):
    run=dict(id=10,run_attempt=1,head_sha=SHA,head_branch="main",event="push",path=WORKFLOW,
             status="completed",conclusion="success",repository={"full_name":REPO},head_repository={"full_name":REPO})
    jobs=[dict(id=i,run_id=10,run_attempt=1,head_sha=SHA,status="completed",conclusion="success",name=n)
          for i,n in enumerate(("verify","bwe-cpu"),100)]
    art=dict(id=20,expired=False,name="autopilot-report-10",digest="sha256:"+r["artifactSha256"],
             size_in_bytes=1000,workflow_run=dict(id=10,head_sha=SHA,head_branch="main"))
    return run,jobs,art
def release(r,files,draft=True):
    return dict(id=45,tag_name="v"+r["version"],prerelease=True,draft=draft,target_commitish=SHA,
                assets=[dict(id=i,name=n,state="uploaded",size=len(d),digest="sha256:"+sha256(d))
                        for i,(n,d) in enumerate(files.items(),1)])
class GitHubReleaseTests(unittest.TestCase):

    def test_main_head_requires_exact_ref_and_commit_observations(self):
        from publication.github_release import main_head

        r, *_ = fixture()
        ref = {"ref": "refs/heads/main", "object": {"type": "commit", "sha": SHA}}
        commit = {"sha": SHA, "tree": {"sha": TREE}}
        with patch("publication.github_release.api", side_effect=[ref, commit]) as api_mock:
            main_head(r)
            self.assertEqual([c.args[0] for c in api_mock.call_args_list],
                             ["git/ref/heads/main", "git/commits/" + SHA])

    def test_invalid_main_observation_stops_before_ci_lookup(self):
        r, *_ = fixture()
        ref = {"ref": "refs/heads/main", "object": {"type": "commit", "sha": SHA}}
        commit = {"sha": SHA, "tree": {"sha": TREE}}
        for observations, message in (
            ([None], "Malformed main ref metadata"),
            ([dict(ref, object=None)], "Malformed main ref metadata"),
            ([dict(ref, ref="refs/heads/other")], "Malformed main ref metadata"),
            ([dict(ref, object={"type": "commit", "sha": "c" * 40})], "main changed"),
            ([ref, None], "Malformed source commit metadata"),
            ([ref, dict(commit, tree=None)], "Malformed source commit metadata"),
            ([ref, dict(commit, sha="c" * 40)], "Source commit mismatch"),
            ([ref, dict(commit, tree={"sha": "c" * 40})], "Source tree mismatch"),
        ):
            with self.subTest(message=message, observations=observations), patch(
                "publication.github_release.api", side_effect=observations
            ) as api_mock, patch("publication.github_release.gh") as gh_mock:
                with self.assertRaisesRegex(ValueError, message):
                    publish(r)
                self.assertEqual(api_mock.call_count, len(observations))
                gh_mock.assert_not_called()

    def test_exact_package_and_two_assets(self):
        r,i,o,_=fixture();self.assertEqual(verify_package(r,o),i)
        self.assertEqual(len(release_files(r,i)),2)
    def test_prerelease_only_and_explicit_authorization(self):
        r,*_=fixture()
        for change in ({"version":"0.39.5"},{"version":"0.39.5-07"},{"version":"x;rm"},
                       {"publicDistributionAuthorized":False},{"publicDistributionAuthorized":1},
                       {"repository":"other/repo"},{"runId":True},{"sourceSha":"main"}):
            with self.subTest(change=change),self.assertRaises(ValueError):validate_request(dict(r,**change))
    def test_ci_exact_attempt(self):
        r,*_=fixture();validate_ci(r,*observations(r))
        for change in ({"head_sha":TREE},{"head_branch":"other"},{"event":"pull_request"},
                       {"path":"other.yml"},{"run_attempt":2},{"conclusion":"failure"}):
            run,jobs,art=observations(r);run.update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):validate_ci(r,run,jobs,art)
    def test_ci_rejects_non_integer_identity_observations(self):
        r,*_=fixture()
        for row_name, field, invalid in (
            ("run", "id", 10.0), ("run", "run_attempt", True),
            ("job", "run_id", 10.0), ("job", "run_attempt", 1.0),
            ("artifact", "id", 20.0), ("binding", "id", 10.0),
        ):
            run,jobs,artifact=observations(r)
            rows={"run":run,"job":jobs[0],"artifact":artifact,"binding":artifact["workflow_run"]}
            rows[row_name][field]=invalid
            with self.subTest(row_name=row_name,field=field),self.assertRaises(ValueError):
                validate_ci(r,run,jobs,artifact)

    def test_provenance_requires_integer_ids(self):
        for field, invalid in (("runId", 10.0), ("runAttempt", True)):
            r,_,_,files=fixture()
            provenance=json.loads(files["source-provenance.json"])
            provenance[field]=invalid
            files["source-provenance.json"]=json.dumps(provenance)
            outer=packed(files)
            r["artifactSha256"]=sha256(outer)
            with self.subTest(field=field),self.assertRaises(ValueError):
                verify_package(r,outer)

    def test_source_object_ids_must_not_be_null(self):
        r,*_=fixture()
        for field in ("sourceSha", "sourceTree"):
            with self.subTest(field=field),self.assertRaises(ValueError):
                validate_request(dict(r, **{field:"0"*40}))

    def test_required_jobs_and_duplicate_rejected(self):
        r,*_=fixture()
        for bad in ("missing","duplicate","failed","stale"):
            run,jobs,art=observations(r)
            if bad=="missing":jobs.pop()
            elif bad=="duplicate":jobs[1]["id"]=jobs[0]["id"]
            elif bad=="failed":jobs[1]["conclusion"]="failure"
            else:jobs[1]["run_attempt"]=2
            with self.subTest(bad=bad),self.assertRaises(ValueError):validate_ci(r,run,jobs,art)
    def test_malformed_ci_rows_report_validation_error(self):
        r, *_ = fixture()
        cases = (
            ("run", None, "Malformed CI run"),
            ("repository", ["name"], "Malformed CI run"),
            ("head_repository", None, "Malformed CI run"),
            ("job", None, "Missing or ambiguous CI jobs"),
            ("job_name", ["verify"], "Missing or ambiguous CI jobs"),
            ("job_id", {}, "Missing or ambiguous CI jobs"),
            ("artifact", [], "Malformed artifact"),
            ("workflow_run", None, "Malformed artifact"),
        )
        for field, invalid, message in cases:
            run, jobs, artifact = observations(r)
            if field == "run":
                run = invalid
            elif field in ("repository", "head_repository"):
                run[field] = invalid
            elif field == "job":
                jobs[0] = invalid
            elif field.startswith("job_"):
                jobs[0][field[4:]] = invalid
            elif field == "artifact":
                artifact = invalid
            else:
                artifact["workflow_run"] = invalid
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, message):
                validate_ci(r, run, jobs, artifact)

    def test_malformed_job_envelopes_stop_before_artifact_fetch(self):
        r, *_ = fixture()
        run, jobs, _ = observations(r)
        for envelope in (None, [], {"total_count": len(jobs)},
                         {"total_count": len(jobs), "jobs": {}}):
            with self.subTest(envelope=envelope), patch(
                "publication.github_release.main_head"
            ), patch("publication.github_release.api", side_effect=[run, envelope]) as api_mock, patch(
                "publication.github_release.gh"
            ) as gh_mock:
                with self.assertRaisesRegex(ValueError, "Unexpected CI job count"):
                    publish(r)
                self.assertEqual(api_mock.call_count, 2)
                gh_mock.assert_not_called()

    def test_malformed_release_inventory_stops_before_asset_read(self):
        from publication.github_release import readback
        r, inner, *_ = fixture()
        files = release_files(r, inner)
        for field, invalid in (("release", None), ("assets", None), ("asset", None),
                               ("name", {}), ("id", [])):
            candidate = release(r, files)
            if field == "release":
                candidate = invalid
            elif field == "assets":
                candidate["assets"] = invalid
            elif field == "asset":
                candidate["assets"][0] = invalid
            else:
                candidate["assets"][0][field] = invalid
            with self.subTest(field=field), patch("publication.github_release.gh") as gh_mock:
                with self.assertRaisesRegex(ValueError, "Malformed release|asset inventory mismatch"):
                    readback(r, candidate, files, draft=True)
                gh_mock.assert_not_called()

    def test_artifact_expired_or_wrong_binding(self):
        r,*_=fixture()
        for change in ({"expired":True},{"id":21},{"digest":"sha256:"+"f"*64},{"workflow_run":{}}):
            run,jobs,art=observations(r);art.update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):validate_ci(r,run,jobs,art)
    def test_outer_digest_mismatch(self):
        r,i,o,_=fixture()
        with self.assertRaises(ValueError):verify_package(r,o+b"x")
    def test_provenance_wrong_attempt(self):
        r,i,o,f=fixture()
        p=json.loads(f["source-provenance.json"]);p["runAttempt"]=2
        f["source-provenance.json"]=json.dumps(p);o=packed(f);r["artifactSha256"]=sha256(o)
        with self.assertRaises(ValueError):verify_package(r,o)
    def test_member_digest_mismatch(self):
        r,i,o,f=fixture();p=json.loads(f["private-package.json"]);p["fileSha256"]["plugin.json"]="f"*64
        f["private-package.json"]=json.dumps(p);o=packed(f);r["artifactSha256"]=sha256(o)
        with self.assertRaises(ValueError):verify_package(r,o)
    def test_unsafe_outer_path(self):
        r,i,o,f=fixture();f["../bad"]=b"x";o=packed(f);r["artifactSha256"]=sha256(o)
        with self.assertRaises(ValueError):verify_package(r,o)

    def test_receipt_file_count_requires_an_integer(self):
        r, _, _, outer_files = fixture()
        receipt = json.loads(outer_files["private-package.json"])
        receipt["files"] = float(receipt["files"])
        outer_files["private-package.json"] = json.dumps(receipt)
        outer = packed(outer_files)
        r["artifactSha256"] = sha256(outer)
        with self.assertRaisesRegex(ValueError, "Package inventory mismatch"):
            verify_package(r, outer)

    def test_asset_size_requires_an_integer(self):
        r, *_ = fixture()
        files = {"sample.zip": b"x"}
        for size in (True, 1.0):
            observation = release(r, files)
            observation["assets"][0]["size"] = size
            with self.subTest(size=size), self.assertRaisesRegex(
                ValueError, "Release asset metadata mismatch"
            ):
                check_release(r, observation, files, draft=True)

    def test_ci_total_count_requires_an_integer_before_artifact_read(self):
        r, *_ = fixture()
        run, jobs, _ = observations(r)
        with patch("publication.github_release.main_head"), patch(
            "publication.github_release.api",
            side_effect=[run, {"total_count": float(len(jobs)), "jobs": jobs}],
        ) as api_mock, patch("publication.github_release.gh") as gh_mock:
            with self.assertRaisesRegex(ValueError, "Unexpected CI job count"):
                publish(r)
            self.assertEqual(api_mock.call_count, 2)
            gh_mock.assert_not_called()

    def test_release_identity_and_assets(self):
        r,i,*_=fixture();files=release_files(r,i);d=release(r,files);check_release(r,d,files,draft=True)
        for change in ({"draft":False},{"prerelease":False},{"target_commitish":TREE},{"assets":[]}):
            with self.subTest(change=change),self.assertRaises(ValueError):check_release(r,dict(d,**change),files,draft=True)
    def test_asset_digest_rejected(self):
        r,i,*_=fixture();files=release_files(r,i);d=release(r,files)
        d["assets"][0]["digest"]="sha256:"+"f"*64
        with self.assertRaises(ValueError):check_release(r,d,files,draft=True)
    def test_denial_before_any_api(self):
        r,*_=fixture();r["publicDistributionAuthorized"]=False
        with patch("publication.github_release.gh") as gh:
            with self.assertRaises(ValueError):publish(r)
            gh.assert_not_called()
    def test_existing_draft_never_overwritten(self):
        r,i,o,_=fixture();files=release_files(r,i);run,jobs,art=observations(r)
        with patch("publication.github_release.main_head"),patch("publication.github_release.api",side_effect=[run,{"total_count":2,"jobs":jobs},art]),patch("publication.github_release.gh",return_value=o) as gh,patch("publication.github_release.release_matches",return_value=[release(r,files)]),patch("publication.github_release.tag_matches",return_value=[]):
            with self.assertRaises(ValueError):publish(r)
            self.assertEqual(gh.call_count,1)
    def test_published_idempotent_readback_only(self):
        r,i,o,_=fixture();files=release_files(r,i);run,jobs,art=observations(r)
        with patch("publication.github_release.main_head"),patch("publication.github_release.api",side_effect=[run,{"total_count":2,"jobs":jobs},art]),patch("publication.github_release.gh",return_value=o) as gh,patch("publication.github_release.release_matches",return_value=[release(r,files,False)]),patch("publication.github_release.tag_matches",return_value=[{"object":{"sha":SHA}}]),patch("publication.github_release.readback") as verify:
            self.assertEqual(publish(r)["status"],"ALREADY_VERIFIED")
            self.assertEqual(gh.call_count,1);verify.assert_called_once()
    def test_readback_binary_mismatch(self):
        from publication.github_release import readback
        r,i,*_=fixture();files=release_files(r,i)
        with patch("publication.github_release.gh",return_value=b"wrong"):
            with self.assertRaises(ValueError):readback(r,release(r,files),files,draft=True)
    def test_draft_verified_before_publish(self):
        r,i,o,_=fixture();files=release_files(r,i);run,jobs,art=observations(r)
        d=release(r,files);p=release(r,files,False);events=[]
        def g(*args):
            events.append(args)
            return o if args[0]=="api" and "artifacts" in args[-1] else b""
        with patch("publication.github_release.main_head"),patch("publication.github_release.api",side_effect=[run,{"total_count":2,"jobs":jobs},art]),patch("publication.github_release.gh",side_effect=g),patch("publication.github_release.release_matches",side_effect=[[],[],[d],[d],[p]]),patch("publication.github_release.tag_matches",side_effect=[[],[],[],[{"object":{"sha":SHA}}]]),patch("publication.github_release.readback",side_effect=lambda *a,**kw:events.append(("readback",kw["draft"]))):
            self.assertEqual(publish(r)["status"],"RELEASE_READBACK_VERIFIED")
        draft=next(i for i,e in enumerate(events) if e[:2]==("release","create"))
        check=events.index(("readback",True))
        mutation=next(i for i,e in enumerate(events) if e[:3]==("api","--method","PATCH"))
        self.assertLess(draft,check);self.assertLess(check,mutation)
        self.assertEqual(events[-1],("readback",False))

    def test_asset_replacement_after_readback_stops_before_publication(self):
        r, inner, outer, _ = fixture()
        files = release_files(r, inner)
        run, jobs, artifact = observations(r)
        draft = release(r, files)
        refreshed = copy.deepcopy(draft)
        refreshed["assets"][0]["id"] = 73
        attempted = []

        def observe_gh(*args):
            attempted.append(args)
            return outer if args[0] == "api" and "artifacts" in args[-1] else b""

        with patch("publication.github_release.main_head"), patch(
            "publication.github_release.api", side_effect=[run, {"total_count": 2, "jobs": jobs}, artifact]
        ), patch("publication.github_release.gh", side_effect=observe_gh), patch(
            "publication.github_release.release_matches", side_effect=[[], [], [draft], [refreshed]]
        ), patch("publication.github_release.tag_matches", return_value=[]), patch(
            "publication.github_release.readback"
        ) as verified:
            with self.assertRaisesRegex(ValueError, "Draft assets changed"):
                publish(r)
            verified.assert_called_once_with(r, draft, files, draft=True)
        self.assertNotIn(("api", "--method", "PATCH"), [args[:3] for args in attempted])


class ReleaseInventoryTests(unittest.TestCase):
    def test_paginated_release_inventory_requires_explicit_lists(self):
        from publication.github_release import api_pages

        for payload in ({}, [], [None], [[{"tag_name": "v1"}], {}]):
            with self.subTest(payload=payload), patch(
                "publication.github_release.gh", return_value=json.dumps(payload).encode()
            ), self.assertRaisesRegex(ValueError, "Malformed paginated"):
                api_pages("releases?per_page=100")
        with patch("publication.github_release.gh", return_value=b"[[]]"):
            self.assertEqual(api_pages("releases?per_page=100"), [])

    def test_release_inventory_invalid_rows_do_not_count_as_absence(self):
        from publication.github_release import release_matches

        for payload in ([[None]], [[{}]], [[{"tag_name": 5}]]):
            with self.subTest(payload=payload), patch(
                "publication.github_release.gh", return_value=json.dumps(payload).encode()
            ), self.assertRaisesRegex(ValueError, "Malformed release"):
                release_matches("v1")
        with patch("publication.github_release.gh", return_value=b'[[{"tag_name":"v1"}],[{"tag_name":"v2"}]]'):
            self.assertEqual(release_matches("v1"), [{"tag_name": "v1"}])

    def test_matching_refs_requires_shape_and_exact_identity(self):
        from publication.github_release import tag_matches

        for payload in ({}, [None], [{"ref": "refs/tags/v1"}],
                        [{"ref": "refs/tags/v1", "object":{"sha":"not-a-sha"}}]):
            with self.subTest(payload=payload), patch(
                "publication.github_release.api", return_value=payload
            ), self.assertRaisesRegex(ValueError, "Malformed tag"):
                tag_matches("v1")
        row = {"ref": "refs/tags/v1", "object": {"sha": SHA}}
        later = {"ref": "refs/tags/v10", "object": {"sha": TREE}}
        with patch("publication.github_release.api", return_value=[later, row]):
            self.assertEqual(tag_matches("v1"), [row])
