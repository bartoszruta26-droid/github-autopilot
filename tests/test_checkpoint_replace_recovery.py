"""Exercise failed local replacement before a new checkpoint is visible."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from autopilot.checkpoint import advance_revision, load_checkpoint_file, save_checkpoint_file


class CheckpointReplaceRecoveryTests(unittest.TestCase):
    def test_failed_replace_preserves_previous_bytes_and_leaves_no_staging_file(self):
        old = {"repository": "demo/fixture", "branch": "draft",
               "checkpointRevision": 0, "tasks": []}
        new = advance_revision(old, 0)
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            path = folder / "state.json"
            save_checkpoint_file(old, path)
            before = path.read_bytes()
            inventory = sorted(x.name for x in folder.iterdir())
            with patch("autopilot.checkpoint.os.replace", side_effect=OSError("fixture replacement refused")) as call:
                with self.assertRaisesRegex(OSError, "fixture replacement refused"):
                    save_checkpoint_file(new, path, expected_revision=0)
            call.assert_called_once()
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(load_checkpoint_file(path), old)
            self.assertEqual(sorted(x.name for x in folder.iterdir()), inventory)
            save_checkpoint_file(new, path, expected_revision=0)
            self.assertEqual(load_checkpoint_file(path), new)
            self.assertEqual(sorted(x.name for x in folder.iterdir()), inventory)
