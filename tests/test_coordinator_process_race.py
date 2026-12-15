"""Opt-in local stress test. From the repository root run

AUTOPILOT_PROCESS_RACE=1 python -m unittest discover -s tests -p test_coordinator_process_race.py
"""
from collections import Counter
from contextlib import closing
import multiprocessing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest

from autopilot.local_coordinator import CoordinatorConflict, LocalCoordinator


def _initialize(path, gate):
    global _path, _gate
    _path, _gate = path, gate


def _claim(item):
    session, task, window, auth, branch = item
    store = LocalCoordinator(_path)
    _gate.wait(timeout=30)
    try:
        store.claim(session, task, expected_revision=0, observed_head="a" * 40,
                    window_key=window, estimated_seconds=10, **auth)
    except CoordinatorConflict as error:
        if str(error) != "Branch already reserved":
            raise
        return None
    return branch


@unittest.skipUnless(os.name == "posix" and os.getenv("AUTOPILOT_PROCESS_RACE") == "1",
                     "opt-in test requiring 30 local processes")
class CoordinatorProcessRace(unittest.TestCase):
    def test_one_claim_per_branch_without_charging_losers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "queue.sqlite"
            store = LocalCoordinator(path)
            work = []
            for branch in ("one", "two", "three"):
                for index in range(10):
                    auth = dict(worker_id=f"worker-{index}", authorized=True)
                    session = store.register_session(
                        repository="owner/repo", branch=branch,
                        session_id=f"session-{index}", **auth)
                    task = store.register_task(
                        session, task_id=f"task-{index}", operation_key=f"op-{branch}-{index}",
                        head="a" * 40, **auth)
                    window = store.open_admission(
                        session, run_id="run-a", duration_seconds=300, reserve_seconds=10,
                        start_limit=10, **auth)
                    work.append((session, task["taskKey"], window, auth, branch))

            ctx = multiprocessing.get_context("spawn")
            gate = ctx.Barrier(len(work))
            with ctx.Pool(len(work), initializer=_initialize, initargs=(path, gate)) as pool:
                results = pool.map_async(_claim, work, chunksize=1).get(timeout=60)
            self.assertEqual(Counter(results), {None: 27, "one": 1, "two": 1, "three": 1})

            reopened = LocalCoordinator(path)
            for session, _, _, auth, _ in work[::10]:
                self.assertEqual(reopened.admission(session, **auth)["remainingStarts"], 9)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM admission_charges").fetchone(), (3,))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM task_leases").fetchone(), (3,))
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
