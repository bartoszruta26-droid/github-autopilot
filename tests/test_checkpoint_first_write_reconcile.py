"""First-write failures before and after the atomic rename differ."""
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from autopilot.checkpoint import advance_revision, load_checkpoint_file, save_checkpoint_file


class FirstWriteReconciliationTests(unittest.TestCase):
    def test_creation_failure_requires_readback_before_retry(self):
        real_fsync = os.fsync
        original = dict(repository="fixture/project", branch="dev",
                        checkpointRevision=0, head="a"*40, version=1, tasks=[])
        for after_rename in (False, True):
            with self.subTest(after_rename=after_rename), TemporaryDirectory() as work:
                path = Path(work) / "checkpoint.json"

                def sync(fd):
                    if stat.S_ISDIR(os.fstat(fd).st_mode) == after_rename:
                        raise OSError("fixture fsync")
                    return real_fsync(fd)

                with patch("autopilot.checkpoint.os.fsync", side_effect=sync):
                    with self.assertRaisesRegex(OSError, "fixture fsync"):
                        save_checkpoint_file(original, path)
                if after_rename:
                    observed = load_checkpoint_file(path)
                    self.assertEqual(observed, original)
                    accepted = path.read_bytes()
                    with self.assertRaisesRegex(ValueError, "needs expected_revision"):
                        save_checkpoint_file(original, path)
                    self.assertEqual(path.read_bytes(), accepted)
                    updated = advance_revision(observed, 0)
                    save_checkpoint_file(updated, path, expected_revision=0)
                    self.assertEqual(load_checkpoint_file(path), updated)
                else:
                    self.assertFalse(path.exists())
                    save_checkpoint_file(original, path)
                    self.assertEqual(load_checkpoint_file(path), original)
