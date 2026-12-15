"""A stale local writer must reread the accepted checkpoint before appending."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autopilot.checkpoint import load_checkpoint_file, save_checkpoint_file


def task(key):
    return dict(id=key, state="READY", dependsOn=[], acceptance=["check"], evidence=[])


class CheckpointStaleWriterTests(unittest.TestCase):
    def test_next_revision_number_does_not_authorize_a_stale_base(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            original = dict(repository="fixture/queue", branch="dev",
                            head="a"*40, version=1, checkpointRevision=0,
                            tasks=[task("initial")])
            save_checkpoint_file(original, path)
            first, second = load_checkpoint_file(path), load_checkpoint_file(path)
            first["checkpointRevision"] = 1
            first["tasks"].append(task("first"))
            save_checkpoint_file(first, path, expected_revision=0)
            accepted_bytes = path.read_bytes()

            # Candidate already has the next revision number; its base is still zero.
            second["checkpointRevision"] = 2
            second["tasks"].append(task("second"))
            with self.assertRaisesRegex(ValueError, "Stale checkpoint revision"):
                save_checkpoint_file(second, path, expected_revision=0)
            self.assertEqual(path.read_bytes(), accepted_bytes)

            rebased = deepcopy(load_checkpoint_file(path))
            rebased["checkpointRevision"] = 2
            rebased["tasks"].append(task("second"))
            save_checkpoint_file(rebased, path, expected_revision=1)
            self.assertEqual(load_checkpoint_file(path), rebased)
            self.assertEqual([row["id"] for row in rebased["tasks"]],
                             ["initial", "first", "second"])
