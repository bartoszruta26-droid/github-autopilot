"""Offline regression: rejected observations must not reserve a branch."""
import unittest

from autopilot.parallel_wave import plan_wave


class RejectedObservationTests(unittest.TestCase):
    def test_only_fresh_observations_can_consume_a_branch_and_worker(self):
        repo, branch, head = "example/fixture", "work", "a" * 40
        shape = dict(repository=repo, branch=branch, head=head,
                     observedHead=head, dependenciesVerified=True)
        for invalid, reason in [
            (dict(observedHead="b" * 40), "HEAD_CHANGED"),
            (dict(dependenciesVerified=False), "DEPENDENCY_UNVERIFIED"),
        ]:
            with self.subTest(reason=reason):
                tasks = [
                    dict(shape, taskId="fresh", priority=1),
                    {**shape, "taskId": "rejected", "priority": 100, **invalid},
                ]
                result = plan_wave(
                    tasks, [dict(workerId="worker", available=True, authorized=True)],
                    max_parallel=1, authorized=True, remaining_starts=1,
                    worker_scopes={"worker": [(repo, branch)]},
                )
                self.assertEqual(result["deferred"], {"rejected": reason})
                self.assertEqual(result["assignments"], [{
                    "taskId": "fresh", "workerId": "worker", "repository": repo,
                    "branch": branch, "head": head,
                }])
                self.assertEqual(result["execution"], "ADVISORY_ONLY")
