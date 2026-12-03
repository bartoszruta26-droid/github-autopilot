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
