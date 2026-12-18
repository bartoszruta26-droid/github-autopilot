"""Synthetic local scope benchmark. Run from repository root with
PYTHONPATH=. python tests/benchmark_coordinator_scope.py
"""
from contextlib import closing
from pathlib import Path
import sqlite3
from statistics import median
import tempfile
from time import perf_counter

from autopilot.local_coordinator import LocalCoordinator


def main():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "queue.sqlite"
        store = LocalCoordinator(path)
        auth = dict(worker_id="worker-a", authorized=True)
        session = store.register_session(
            repository="owner/repo", branch="dev", session_id="a", **auth)
        store.register_task(session, task_id="task-a", operation_key="op-a",
                            head="a"*40, **auth)
        # Populate unrelated branches outside the measured interval.
        with closing(sqlite3.connect(path)) as db, db:
            db.executemany(
                "INSERT INTO tasks(key,operation,repository,branch,head,dependencies,"
                "state,revision,attempts,owner) VALUES (?,?, 'owner/repo',?,?,'[]','READY',0,0,NULL)",
                ((f"{n:064x}", f"op-{n}", f"other-{n%100}", "a"*40) for n in range(20000)))
        for method, kwargs in ((store.plan_next, {"observed_head": "a"*40}),
                               (store.dashboard, {}), (store.events, {})):
            samples = []
            for _ in range(21):
                start = perf_counter()
                method(session, **auth, **kwargs)
                samples.append((perf_counter() - start) * 1000)
            print(f"{method.__name__} median (21 reads): {median(samples):.3f} ms")


if __name__ == "__main__":
    main()
