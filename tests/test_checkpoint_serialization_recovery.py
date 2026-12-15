"""Failed serialization must not publish a partial local checkpoint."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autopilot.checkpoint import load_checkpoint_file, save_checkpoint_file


def snapshot(revision):
    return {"version": 1, "repository": "fixture/queue", "branch": "main",
            "head": "a" * 40, "checkpointRevision": revision, "tasks": []}


class CheckpointSerializationRecoveryTests(unittest.TestCase):
    def test_failed_initial_write_leaves_no_checkpoint_and_can_restart_at_zero(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            with self.assertRaisesRegex(ValueError, "Out of range float"):
                save_checkpoint_file({**snapshot(0), "zzFixture": [1, float("nan")]}, path)
            self.assertFalse(path.exists())
            self.assertTrue(all(item.name.endswith(".lock") for item in path.parent.iterdir()))
            save_checkpoint_file(snapshot(0), path)
            self.assertEqual(load_checkpoint_file(path), snapshot(0))

    def test_failed_update_keeps_exact_bytes_and_does_not_consume_revision(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            save_checkpoint_file(snapshot(0), path)
            previous = path.read_bytes()
            names = {item.name for item in path.parent.iterdir()}
            broken = {**snapshot(1), "zzFixture": {"values": [1, float("inf")]}}
            with self.assertRaisesRegex(ValueError, "Out of range float"):
                save_checkpoint_file(broken, path, expected_revision=0)
            self.assertEqual(path.read_bytes(), previous)
            self.assertEqual({item.name for item in path.parent.iterdir()}, names)
            observed = load_checkpoint_file(path)
            self.assertEqual(observed, snapshot(0))
            save_checkpoint_file(snapshot(1), path,
                                 expected_revision=observed["checkpointRevision"])
            self.assertEqual(load_checkpoint_file(path), snapshot(1))
