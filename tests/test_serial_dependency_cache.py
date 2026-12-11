"""Transaction-scoped dependency verification regression for serial planning."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from autopilot.local_coordinator import LocalCoordinator


class SerialDependencyCacheTests(unittest.TestCase):
    def test_shared_predecessor_evidence_checked_once_per_plan(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalCoordinator(Path(directory) / "queue.sqlite")
            scope = dict(repository="owner/repo", branch="dev", authorized=True)
            owner = store.register_session(session_id="owner", worker_id="owner", **scope)
            verifier = store.register_session(session_id="reviewer", worker_id="reviewer", **scope)
            head, result = "a"*40, "b"*40
            root = store.register_task(owner, worker_id="owner", task_id="root",
                operation_key="root-op", head=head, authorized=True)["taskKey"]
            claim = store.claim(owner, root, worker_id="owner", expected_revision=0,
                observed_head=head, authorized=True)
            pending = store.submit_result(owner, root, worker_id="owner",
                expected_revision=claim["revision"], generation=claim["lease"]["generation"],
                result_head=result, authorized=True)
            store.verify_result(verifier, root, worker_id="reviewer",
                expected_revision=pending["revision"], observed_commit=result,
                observed_head=result, content_match=True, diff_in_scope=True, ci_head=result,
                ci_status="success", executor_stopped=True, evidence_id="root-proof",
                authorized=True, authenticated=True)
            keys = [store.register_task(owner, worker_id="owner", task_id=f"step-{i}",
                operation_key=f"op-{i}", head=result, dependencies=[root],
                authorized=True)["taskKey"] for i in range(10)]
            with patch.object(store, "_dependency_verified", wraps=store._dependency_verified) as check:
                decision = store.plan_next(owner, worker_id="owner", observed_head=result,
                    authorized=True, priorities={keys[-1]: 100})
                self.assertEqual(decision["action"], "CLAIM_CANDIDATE")
                self.assertEqual(decision["task"]["taskKey"], keys[-1])
                self.assertEqual(check.call_count, 1)
                # Reuse must never escape the current read transaction.
                store.plan_next(owner, worker_id="owner", observed_head=result, authorized=True)
                self.assertEqual(check.call_count, 2)


if __name__ == "__main__":
    unittest.main()
