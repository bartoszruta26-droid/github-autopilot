"""Logical receipts remain distinct from repository display spelling."""
import unittest

from autopilot.run_reporting import METRICS, summarize_runs


def record(run_id, repo, task_id, operation_id):
    pending = dict(id=task_id, state="READY", dependsOn=[],
                   acceptance=["fixture"], evidence=[])
    done = dict(pending, state="DONE", operationKey=operation_id,
                evidence=["synthetic verified receipt"])
    baseline = dict(version=1, repository=repo, branch="branch-" + run_id,
                    sessionId="session-" + run_id, head="a" * 40,
                    checkpointRevision=0, tasks=[pending])
    after = dict(baseline, head="b" * 40, checkpointRevision=1, tasks=[done])
    return dict(runId=run_id, baseline=baseline, checkpoint=after,
                observedHead=after["head"], verifiedIds=[task_id], startedAt=None,
                endedAt=None, termination="COMPLETE", terminationRef="stop-" + run_id,
                metrics=dict.fromkeys(METRICS), observation="SYNTHETIC",
                evidenceRef="proof-" + run_id)


class RepositoryAliasReportingTest(unittest.TestCase):
    def test_exact_repository_identity_across_case_aliases(self):
        first = record("first", "Example/Fixture", "work", "op-one")
        options = dict(authorized=True, observation="SYNTHETIC")
        for task_id, operation_id in (("work", "op-two"), ("other", "op-one")):
            with self.subTest(task=task_id, operation=operation_id):
                second = record("second", "example/fixture", task_id, operation_id)
                with self.assertRaisesRegex(ValueError, "Repeated logical completion"):
                    summarize_runs([first, second], **options)

        other = record("second", "example/neighbour", "work", "op-one")
        self.assertEqual(summarize_runs([first, other], **options)["verifiedUnits"], 2)
