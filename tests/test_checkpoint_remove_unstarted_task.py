"""A planned key must survive queue edits, even before an attempt is recorded."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autopilot.checkpoint import load_checkpoint_file, save_checkpoint_file


def task(task_id, **fields):
    return dict(id=task_id, state="READY", dependsOn=[],
                acceptance=["synthetic review"], evidence=[], **fields)


class RemoveUnstartedTaskTests(unittest.TestCase):
    def test_only_unkeyed_unused_task_can_be_removed_from_checkpoint(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            initial = dict(repository="fixture/queue", branch="work", version=1,
                           head="a" * 40, checkpointRevision=0, tasks=[
                               task("reserved", operationKey="fixture-reservation"),
                               task("unplanned"), task("retained")])
            save_checkpoint_file(initial, path)
            previous = path.read_bytes()
            for order in (initial["tasks"], list(reversed(initial["tasks"]))):
                with self.subTest(order=[t["id"] for t in order]):
                    candidate = dict(deepcopy(initial), checkpointRevision=1,
                                     tasks=[t for t in order if t["id"] != "reserved"])
                    with self.assertRaisesRegex(ValueError, "Cannot remove task"):
                        save_checkpoint_file(candidate, path, expected_revision=0)
                    self.assertEqual(path.read_bytes(), previous)

            candidate = deepcopy(initial)
            candidate["checkpointRevision"] = 1
            candidate["tasks"] = [t for t in candidate["tasks"] if t["id"] != "unplanned"]
            save_checkpoint_file(candidate, path, expected_revision=0)
            self.assertEqual(load_checkpoint_file(path), candidate)
