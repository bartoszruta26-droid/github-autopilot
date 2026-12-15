"""Two cooperating processes cannot both publish revision 1."""
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autopilot.checkpoint import load_checkpoint_file, save_checkpoint_file
from autopilot.concurrency import ResourceBusy


def task(task_id):
    return dict(id=task_id, state="READY", dependsOn=[], acceptance=["fixture"], evidence=[])


def contender(path, name, barrier, outcomes):
    checkpoint = load_checkpoint_file(path)
    checkpoint["checkpointRevision"] = 1
    checkpoint["tasks"].append(task(name))
    barrier.wait(timeout=10)
    try:
        save_checkpoint_file(checkpoint, path, expected_revision=0)
    except ResourceBusy:
        outcomes.put((name, "busy"))
    except ValueError as exc:
        outcomes.put((name, str(exc)))
    else:
        outcomes.put((name, "saved"))


class ConcurrentRevisionTests(unittest.TestCase):
    def test_only_one_candidate_commits_without_losing_initial_task(self):
        context = get_context("spawn")
        with TemporaryDirectory() as work:
            path = Path(work) / "checkpoint.json"
            original = dict(repository="fixture/project", branch="dev", head="a"*40,
                            checkpointRevision=0, version=1, tasks=[task("initial")])
            save_checkpoint_file(original, path)
            barrier, outcomes = context.Barrier(2), context.Queue()
            names = ("candidate-a", "candidate-b")
            processes = [context.Process(target=contender, args=(path, name, barrier, outcomes))
                         for name in names]
            started = []
            try:
                for process in processes:
                    process.start()
                    started.append(process)
                results = dict(outcomes.get(timeout=15) for _ in processes)
                for process in processes:
                    process.join(timeout=5)
                    self.assertEqual(process.exitcode, 0)
                self.assertEqual(set(results), set(names))
                self.assertEqual(list(results.values()).count("saved"), 1)
                self.assertEqual(len(results), 2)
                winner = next(name for name, result in results.items() if result == "saved")
                loser = next(name for name in names if name != winner)
                self.assertIn(results[loser], ("busy", "Stale checkpoint revision"))
                accepted_bytes = path.read_bytes()
                stale = {**original, "checkpointRevision": 1,
                         "tasks": [task("initial"), task(loser)]}
                with self.assertRaisesRegex(ValueError, "Stale checkpoint revision"):
                    save_checkpoint_file(stale, path, expected_revision=0)
                self.assertEqual(path.read_bytes(), accepted_bytes)
                self.assertEqual(load_checkpoint_file(path), {
                    **original, "checkpointRevision": 1, "tasks": [task("initial"), task(winner)],
                })
            finally:
                for process in started:
                    if process.is_alive():
                        process.terminate()
                    process.join(timeout=5)
                    process.close()
                outcomes.close()
                outcomes.join_thread()
