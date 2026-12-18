import sqlite3
import tempfile
import unittest
from pathlib import Path

from autopilot.local_coordinator import CoordinatorConflict, LocalCoordinator


class AdmissionIntegrity(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "queue.sqlite"
        self.store = LocalCoordinator(self.path, clock_ns=lambda: 10**12)
        self.auth = dict(worker_id="worker-a", authorized=True)
        self.session = self.store.register_session(
            repository="owner/repo", branch="dev", session_id="session-a", **self.auth)
        task = self.store.register_task(
            self.session, task_id="task-a", operation_key="op-a", head="a"*40, **self.auth)
        window = self.store.open_admission(
            self.session, run_id="run-a", duration_seconds=60, reserve_seconds=10,
            start_limit=2, **self.auth)
        self.store.claim(self.session, task["taskKey"], expected_revision=0, observed_head="a"*40,
                         window_key=window, estimated_seconds=50, **self.auth)

    def reject(self, sql):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA foreign_keys=OFF")
        self.addCleanup(db.close)
        with db:
            self.assertEqual(db.execute(sql).rowcount, 1)
        with self.assertRaises(CoordinatorConflict):
            self.store.admission(self.session, **self.auth)

    def test_exact_fit(self):
        self.assertEqual(self.store.admission(self.session, **self.auth)["remainingStarts"], 1)

    def test_fractional_limit(self):
        self.reject("UPDATE admission_windows SET start_limit=2.5")

    def test_extended_window(self):
        self.reject("UPDATE admission_windows SET deadline_ns=opened_ns+3601000000000")

    def test_fractional_duration(self):
        self.reject("UPDATE admission_windows SET deadline_ns=deadline_ns+1")

    def test_unknown_task(self):
        self.reject("UPDATE admission_charges SET task='missing'")

    def test_wrong_branch(self):
        self.reject("UPDATE tasks SET branch='elsewhere'")

    def test_wrong_repository(self):
        self.reject("UPDATE tasks SET repository='owner/other'")

    def test_future_attempt(self):
        self.reject("UPDATE admission_charges SET attempt=2")

    def test_zero_estimate(self):
        self.reject("UPDATE admission_charges SET estimate_seconds=0")

    def test_before_open(self):
        self.reject("UPDATE admission_charges SET charged_ns=charged_ns-1")

    def test_reserve_overrun(self):
        self.reject("UPDATE admission_charges SET charged_ns=charged_ns+1")
