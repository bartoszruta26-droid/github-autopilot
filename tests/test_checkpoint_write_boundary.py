"""Offline regression for an uncertain local checkpoint write."""
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from autopilot.checkpoint import advance_revision, load_checkpoint_file, save_checkpoint_file


class CheckpointWriteBoundaryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "checkpoint.json"
        self.original = {"repository": "example/demo", "branch": "main",
                         "checkpointRevision": 0, "tasks": []}
        save_checkpoint_file(self.original, self.path)
        self.updated = advance_revision(self.original, 0)
        self.real_fsync = os.fsync

    def fsync_failure(self, directory):
        def fail(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode) == directory:
                raise OSError("synthetic fsync failure")
            return self.real_fsync(fd)
        return fail

    def test_file_sync_failure_leaves_previous_snapshot(self):
        with patch("autopilot.checkpoint.os.fsync", side_effect=self.fsync_failure(False)):
            with self.assertRaisesRegex(OSError, "synthetic fsync failure"):
                save_checkpoint_file(self.updated, self.path, expected_revision=0)
        self.assertEqual(load_checkpoint_file(self.path), self.original)

    def test_directory_sync_failure_requires_readback_before_any_retry(self):
        with patch("autopilot.checkpoint.os.fsync", side_effect=self.fsync_failure(True)):
            with self.assertRaisesRegex(OSError, "synthetic fsync failure"):
                save_checkpoint_file(self.updated, self.path, expected_revision=0)
        self.assertEqual(load_checkpoint_file(self.path), self.updated)
        with self.assertRaisesRegex(ValueError, "Stale checkpoint revision"):
            save_checkpoint_file(self.updated, self.path, expected_revision=0)
        self.assertEqual(load_checkpoint_file(self.path), self.updated)


if __name__ == "__main__":
    unittest.main()
