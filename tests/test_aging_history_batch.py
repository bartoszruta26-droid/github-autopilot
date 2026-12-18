"""Priority aging must preserve order without one history query per candidate."""
from contextlib import contextmanager
from pathlib import Path
import tempfile
import unittest
from autopilot.local_coordinator import LocalCoordinator


class TraceCoordinator(LocalCoordinator):
    def __init__(self, path):
        self.statements = []
        super().__init__(path)

    @contextmanager
    def _transaction(self, **kwargs):
        with super()._transaction(**kwargs) as db:
            db.set_trace_callback(self.statements.append)
            yield db


class AgingHistoryBatchTests(unittest.TestCase):
    def test_scoped_history_reads_are_bounded_by_snapshot_not_queue_size(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TraceCoordinator(Path(directory) / "queue.sqlite")
            scope = dict(repository="owner/repo", branch="dev", authorized=True)
            owner = store.register_session(session_id="owner", worker_id="owner", **scope)
            verifier = store.register_session(session_id="reviewer", worker_id="reviewer", **scope)
            head = "a"*40
            keys = [store.register_task(owner, worker_id="owner", task_id=f"step-{i}",
                    operation_key=f"op-{i}", head=head, authorized=True)["taskKey"]
                    for i in range(10)]
            claimed = store.claim(owner, keys[-1], worker_id="owner", expected_revision=0,
                                  observed_head=head, authorized=True)
            store.reconcile_absence(verifier, keys[-1], worker_id="reviewer",
                expected_revision=claimed["revision"], observed_head=head, effect_absent=True,
                executor_stopped=True, evidence_id="absence-proof",
                authorized=True, authenticated=True)
            newest = store.register_task(owner, worker_id="owner", task_id="new",
                operation_key="new-op", head=head, authorized=True)["taskKey"]
            priorities = {keys[0]: 99, newest: 100}
            args = dict(worker_id="owner", observed_head=head, authorized=True,
                        priorities=priorities)
            self.assertEqual(store.plan_next(owner, **args)["task"]["taskKey"], newest)
            def assert_bounded_history():
                store.statements.clear()
                choice = store.plan_next(owner, aging_every_starts=1, **args)
                self.assertEqual(choice["action"], "CLAIM_CANDIDATE")
                self.assertEqual(choice["task"]["taskKey"], keys[0])
                history_reads = [s for s in store.statements
                                 if s.lstrip().upper().startswith("SELECT")
                                 and "task_events" in s.lower()]
                scoped_reads = [s for s in history_reads if "JOIN tasks" in s]
                audit_reads = [s for s in history_reads if "WHERE task=" in s]
                self.assertEqual(len(scoped_reads), 2, history_reads)
                self.assertEqual(len(audit_reads), 1, history_reads)
                self.assertIn(keys[0], audit_reads[0])
                self.assertEqual(len(history_reads), 3, history_reads)

            assert_bounded_history()
            # Growing the queue must not add per-candidate history reads.
            for i in range(100):
                store.register_task(owner, worker_id="owner", task_id=f"extra-{i}",
                    operation_key=f"extra-op-{i}", head=head, authorized=True)
            assert_bounded_history()
