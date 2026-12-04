"""Release decisions require fresh, exact identities and explicit authority."""
import unittest
from autopilot.release_gates import merge_gate, publication_gate, readback_gate
HEAD="a"*40
BASE="b"*40
TREE="c"*40
MERGE="d"*40
OTHER="e"*40
def ci(name="verify", **kw):
    return {"name":name,"headSha":HEAD,"state":"PASS","runId":12,
            "runAttempt":1,"requiredJobIds":[34],**kw}
def review(**kw):
    return {"headSha":HEAD,"baseSha":BASE,"coverageComplete":True,
            "reviewComplete":True,"hasBlockingFindings":False,
            "hasUnresolvedHigh":False,**kw}
def merge(**kw):
    return {"expected_head":HEAD,"observed_head":HEAD,"reviewed_base":BASE,
            "observed_base":BASE,"authorized":True,"mergeable":True,"draft":False,
            "required_workflows":["verify"],"checks":[ci()],"review":review(),**kw}
def publish(**kw):
    return {"authorized":True,"tested_tree":TREE,"merged_tree":TREE,
            "merge_sha":MERGE,"observed_main":MERGE,
            "plugin_id":"plugins_example","observed_plugin_id":"plugins_example",
            "expected_release":"rel1","observed_release":"rel1",
            "current_version":"0.36.0","candidate_version":"0.37.0",
            "package_verified":True,"metadata_preserved":True,**kw}

class MergeTests(unittest.TestCase):
    def test_exact_ready(self):
        self.assertTrue(merge_gate(**merge())["ready"])
    def test_authorization_required(self):
        self.assertIn("NOT_AUTHORIZED",merge_gate(**merge(authorized=False))["reasons"])
    def test_head_changed(self):
        self.assertIn("HEAD_CHANGED",merge_gate(**merge(observed_head=OTHER))["reasons"])
    def test_base_changed(self):
        self.assertIn("BASE_CHANGED",merge_gate(**merge(observed_base=OTHER))["reasons"])
    def test_draft_or_conflict(self):
        for kw in ({"draft":True},{"mergeable":False}):
            self.assertFalse(merge_gate(**merge(**kw))["ready"])
    def test_missing_workflow(self):
        self.assertFalse(merge_gate(**merge(required_workflows=["verify","lint"]))["ready"])
    def test_stale_check(self):
        self.assertFalse(merge_gate(**merge(checks=[ci(headSha=OTHER)]))["ready"])
    def test_pending_check(self):
        self.assertFalse(merge_gate(**merge(checks=[ci(state="WAITING")]))["ready"])
    def test_duplicate_check_is_ambiguous(self):
        self.assertFalse(merge_gate(**merge(checks=[ci(),ci()]))["ready"])
    def test_empty_workflow_list_rejected(self):
        with self.assertRaises(ValueError):
            merge_gate(**merge(required_workflows=[]))
    def test_review_gate(self):
        for kw in ({"headSha":OTHER},{"reviewComplete":False},{"hasBlockingFindings":True},{"hasUnresolvedHigh":True}):
            with self.subTest(kw=kw):
                self.assertFalse(merge_gate(**merge(review=review(**kw)))["ready"])
    def test_missing_ci_evidence(self):
        self.assertFalse(merge_gate(**merge(checks=[ci(requiredJobIds=[])]))["ready"])


    def test_same_run_cannot_satisfy_two_distinct_workflows(self):
        result = merge_gate(**merge(required_workflows=["verify", "lint"],
            checks=[ci(), ci("lint", requiredJobIds=[35])]))
        self.assertFalse(result["ready"])

    def test_same_job_cannot_satisfy_two_distinct_workflows(self):
        result = merge_gate(**merge(required_workflows=["verify", "lint"],
            checks=[ci(), ci("lint", runId=13)]))
        self.assertFalse(result["ready"])

    def test_distinct_workflow_evidence_allows_merge(self):
        result = merge_gate(**merge(required_workflows=["verify", "lint"],
            checks=[ci(), ci("lint", runId=13, requiredJobIds=[35])]))
        self.assertTrue(result["ready"])

class PublicationTests(unittest.TestCase):
    def test_ready(self):
        self.assertTrue(publication_gate(**publish())["ready"])
    def test_unauthorized(self):
        self.assertFalse(publication_gate(**publish(authorized=False))["ready"])
    def test_merge_tree_mismatch(self):
        self.assertIn("TREE_MISMATCH",publication_gate(**publish(merged_tree=OTHER))["reasons"])
    def test_main_moved(self):
        self.assertFalse(publication_gate(**publish(observed_main=OTHER))["ready"])
    def test_identity_mismatch(self):
        self.assertFalse(publication_gate(**publish(observed_plugin_id="plugins_other"))["ready"])
    def test_release_conflict(self):
        self.assertIn("RELEASE_CHANGED",publication_gate(**publish(observed_release="rel2"))["reasons"])
    def test_no_downgrade_or_republish(self):
        for v in ("0.36.0","0.35.0"):
            self.assertFalse(publication_gate(**publish(candidate_version=v))["ready"])
    def test_package_and_metadata(self):
        for kw in ({"package_verified":False},{"metadata_preserved":False}):
            self.assertFalse(publication_gate(**publish(**kw))["ready"])
    def test_numeric_version_order(self):
        self.assertTrue(publication_gate(**publish(current_version="0.9.0",candidate_version="0.10.0"))["ready"])
    def test_prerelease_numeric_order(self):
        self.assertTrue(publication_gate(**publish(current_version="1.0.0-rc.2",candidate_version="1.0.0-rc.10"))["ready"])

    def test_final_version_outranks_prerelease(self):
        self.assertTrue(publication_gate(**publish(current_version="1.0.0-rc.1",candidate_version="1.0.0"))["ready"])

    def test_build_metadata_not_version_increase(self):
        self.assertFalse(publication_gate(**publish(current_version="0.37.0+old",candidate_version="0.37.0+new"))["ready"])

    def test_invalid_numeric_prerelease(self):
        with self.assertRaises(ValueError):
            publication_gate(**publish(candidate_version="1.0.0-rc.01"))

    def test_invalid_inputs(self):
        for kw in ({"authorized":1},{"candidate_version":"latest"},{"tested_tree":"main"}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                publication_gate(**publish(**kw))

class ReadbackTests(unittest.TestCase):
    def check(self,**kw):
        return readback_gate(**{"plugin_id":"plugins_example","observed_plugin_id":"plugins_example",
             "expected_version":"0.37.0","observed_version":"0.37.0",
             "previous_release":"rel1","returned_release":"rel2","observed_release":"rel2",
             "files_match":True,"metadata_preserved":True,**kw})
    def test_exact_readback(self):
        self.assertTrue(self.check()["verified"])
    def test_stale_readback(self):
        self.assertFalse(self.check(observed_release="rel1")["verified"])
    def test_no_new_release(self):
        self.assertFalse(self.check(returned_release="rel1",observed_release="rel1")["verified"])
    def test_wrong_version_or_files(self):
        self.assertFalse(self.check(observed_version="0.36.0")["verified"])
        self.assertFalse(self.check(files_match=False)["verified"])


class ReviewIdentityTests(unittest.TestCase):
    def test_review_requires_exact_base_and_coverage(self):
        for updates in ({"baseSha":OTHER},{"baseSha":None},
                        {"coverageComplete":False},{"coverageComplete":None}):
            with self.subTest(updates=updates):
                self.assertFalse(merge_gate(**merge(review=review(**updates)))["ready"])

    def test_review_matching_head_base_and_coverage_can_pass(self):
        self.assertTrue(merge_gate(**merge(review=review(baseSha=BASE,coverageComplete=True)))["ready"])

class ReleaseObservationIdentityTests(unittest.TestCase):
    def test_merge_rejects_all_zero_object_ids(self):
        for field in ("expected_head", "observed_head", "reviewed_base", "observed_base"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                merge_gate(**merge(**{field: "0" * 40}))

    def test_publication_rejects_all_zero_object_ids(self):
        for field in ("tested_tree", "merged_tree", "merge_sha", "observed_main"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                publication_gate(**publish(**{field: "0" * 40}))

    def test_same_commit_is_not_a_distinct_merge_candidate(self):
        same = merge(reviewed_base=HEAD, observed_base=HEAD, review=review(baseSha=HEAD))
        out = merge_gate(**same)
        self.assertFalse(out["ready"])
        self.assertIn("NO_DISTINCT_HEAD", out["reasons"])


class ReleaseLabelTests(unittest.TestCase):
    def test_merge_requires_printable_exact_workflow_names(self):
        for name in (" verify", "verify ", "ver\u200bify", "ver\u0085ify", "ver\u202eify"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                merge_gate(**merge(required_workflows=[name], checks=[ci(name)]))

    def test_publication_rejects_nonprinting_release_id(self):
        label = "rel\u200b2"
        with self.assertRaises(ValueError):
            publication_gate(**publish(expected_release=label, observed_release=label))

    def test_readback_rejects_padded_matching_ids(self):
        with self.assertRaises(ValueError):
            ReadbackTests().check(returned_release="rel2 ", observed_release="rel2 ")

    def test_visible_international_workflow_names_are_supported(self):
        name = "Kontrola wydania / jakość"
        self.assertTrue(merge_gate(**merge(required_workflows=[name], checks=[ci(name)]))["ready"])


class ReleaseEvidenceBoundaryTests(unittest.TestCase):
    def test_merge_requires_positive_integer_attempt_and_run(self):
        for field in ("runId", "runAttempt"):
            for value in (None, True, 0, -1, "1"):
                with self.subTest(field=field, value=value):
                    result = merge_gate(**merge(checks=[ci(**{field: value})]))
                    self.assertFalse(result["ready"])
                    self.assertIn("CI_UNVERIFIED:verify", result["reasons"])

    def test_duplicate_or_boolean_required_job_id_is_not_verified(self):
        for ids in ([34, 34], [True], [34, "35"], [34, 0]):
            with self.subTest(ids=ids):
                result = merge_gate(**merge(checks=[ci(requiredJobIds=ids)]))
                self.assertFalse(result["ready"])
                self.assertIn("CI_UNVERIFIED:verify", result["reasons"])

    def test_review_flags_require_explicit_bool_not_coerced_json_values(self):
        for field, value in (("coverageComplete", 1), ("reviewComplete", "true"),
                             ("hasBlockingFindings", 0), ("hasUnresolvedHigh", None)):
            with self.subTest(field=field, value=value):
                result = merge_gate(**merge(review=review(**{field: value})))
                self.assertFalse(result["ready"])
                self.assertIn("REVIEW_UNVERIFIED", result["reasons"])

    def test_readback_requires_exact_build_version_even_with_equal_precedence(self):
        result = ReadbackTests().check(expected_version="0.37.0+build.2",
                                       observed_version="0.37.0+build.1")
        self.assertFalse(result["verified"])
        self.assertIn("VERSION_MISMATCH", result["reasons"])
