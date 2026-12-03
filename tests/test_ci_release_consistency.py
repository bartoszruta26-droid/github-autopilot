"""Reject contradictory CI observations and unsafe release identity labels."""
import unittest
from autopilot.ci_diagnostics import diagnose_ci, plan_repair
from autopilot.release_gates import merge_gate, publication_gate, readback_gate

HEAD = "a" * 40
BASE = "b" * 40


def run(**updates):
    return {"id": 101, "head_sha": HEAD, "run_attempt": 1,
            "status": "completed", "conclusion": "success", **updates}


def job(name="unit", **updates):
    return {"id": 201, "name": name, "run_id": 101, "run_attempt": 1,
            "head_sha": HEAD, "status": "completed", "conclusion": "success", **updates}


class CIObservationConsistencyTests(unittest.TestCase):
    def test_complete_run_cannot_contain_pending_optional_jobs(self):
        for row in (job("optional", id=202, status="queued", conclusion=None),
                    job("optional", id=202, status="completed", conclusion=None)):
            with self.subTest(row=row):
                result = diagnose_ci(HEAD, run(), [job(), row], required_jobs=["unit"])
                self.assertEqual(result["state"], "INCOMPLETE")
                self.assertEqual(plan_repair(result, authorized=True)["action"], "INSPECT")

    def test_successful_run_cannot_carry_observed_failure_cause(self):
        for cause in ("TEST_FAILURE", "BUILD_FAILURE", "INFRASTRUCTURE"):
            with self.subTest(cause=cause):
                result = diagnose_ci(HEAD, run(), [job()], required_jobs=["unit"], failure_cause=cause)
                self.assertEqual(result["state"], "INCOMPLETE")

    def test_completed_optional_skips_are_not_required_failures(self):
        result = diagnose_ci(HEAD, run(), [job(), job("optional", id=202, conclusion="skipped")],
                             required_jobs=["unit"])
        self.assertEqual(result["state"], "PASS")

    def test_interrupted_run_retains_distinct_classification(self):
        result = diagnose_ci(HEAD, run(conclusion="cancelled"),
            [job(status="queued", conclusion=None)], required_jobs=["unit"])
        self.assertEqual(result["state"], "INTERRUPTED")

    def test_required_and_observed_job_names_reject_controls(self):
        for name in ("a\nb", "a\x7fb", "a\tb"):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    diagnose_ci(HEAD, run(), [job(name)], required_jobs=[name])
                with self.assertRaises(ValueError):
                    diagnose_ci(HEAD, run(), [job(), job(name, id=202)], required_jobs=["unit"])


class ReleaseIdentityConsistencyTests(unittest.TestCase):
    def test_workflow_requirements_reject_controls(self):
        for name in ("ci\nsecond", "ci\x7f", "ci\tname"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                merge_gate(expected_head=HEAD, observed_head=HEAD, reviewed_base=BASE,
                    observed_base=BASE, authorized=True, mergeable=True, draft=False,
                    required_workflows=[name], checks=[], review={})

    def test_publication_ids_reject_controls(self):
        args = dict(authorized=True, tested_tree=HEAD, merged_tree=HEAD, merge_sha=HEAD,
                    observed_main=HEAD, plugin_id="plugin", observed_plugin_id="plugin",
                    expected_release="rel1", observed_release="rel1", current_version="0.39.4",
                    candidate_version="0.39.5", package_verified=True, metadata_preserved=True)
        for keys in (("plugin_id", "observed_plugin_id"), ("expected_release", "observed_release")):
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                publication_gate(**{**args, **{key: "bad\nidentity" for key in keys}})

    def test_readback_ids_reject_controls(self):
        args = dict(plugin_id="plugin", observed_plugin_id="plugin", expected_version="0.39.5",
                    observed_version="0.39.5", previous_release="rel1", returned_release="rel2",
                    observed_release="rel2", files_match=True, metadata_preserved=True)
        for keys in (("plugin_id", "observed_plugin_id"), ("returned_release", "observed_release"),
                     ("previous_release",)):
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                readback_gate(**{**args, **{key: "bad\x7fidentity" for key in keys}})


class OptionalCIObservationTests(unittest.TestCase):
    def verify(self, **kw):
        from autopilot.operation_guard import verify_write
        return verify_write(**{"commit_sha":HEAD,"observed_commit":HEAD,
            "content_match":True,"diff_in_scope":True,"tests_required":False,**kw})

    def test_optional_ci_cannot_use_another_commit(self):
        for status in ("success","failure","pending"):
            with self.subTest(status=status):
                self.assertFalse(self.verify(ci_head=BASE,ci_status=status)["verified"])

    def test_status_without_head_is_not_evidence(self):
        for status in ("success","failure","pending"):
            with self.subTest(status=status):
                self.assertFalse(self.verify(ci_status=status)["verified"])

    def test_head_without_status_is_incomplete(self):
        self.assertFalse(self.verify(ci_head=HEAD)["verified"])

    def test_no_optional_ci_and_matching_success_remain_valid(self):
        self.assertTrue(self.verify()["verified"])
        self.assertTrue(self.verify(ci_head=HEAD,ci_status="success")["verified"])

    def test_matching_negative_optional_ci_remains_blocked(self):
        for status in ("failure","pending","skipped","cancelled"):
            with self.subTest(status=status):
                self.assertFalse(self.verify(ci_head=HEAD,ci_status=status)["verified"])


class IntegrationIdentityConsistencyTests(unittest.TestCase):
    def test_registry_rejects_invalid_session_identity(self):
        from autopilot.registry import select_capabilities
        for value in (""," ","s\n1","s\x7f1","s\t1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                select_capabilities([],[],session=value)

    def test_registry_rejects_invalid_candidate_session(self):
        from autopilot.registry import select_capabilities
        for value in (""," ","s\n1","s\x7f1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                select_capabilities(["review"],[dict(name="QA",capabilities=["review"],
                    status="AVAILABLE",evidence="observed",authorized=True,cost=1,
                    session=value)],session="s1")

    def test_host_routing_rejects_control_characters_in_provider(self):
        from autopilot.host_routing import route_operation
        for value in ("QA\nprovider","QA\x7f","QA\tprovider"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                route_operation(host="WORK",host_observed=True,operation="ui.test",
                    authorized=True,direct_available=True,direct_sufficient=True,
                    direct_provider=value)
