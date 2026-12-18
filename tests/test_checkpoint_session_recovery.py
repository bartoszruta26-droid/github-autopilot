"""A local queue revision cannot transfer the checkpoint to a different session."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autopilot.checkpoint import load_checkpoint_file, save_checkpoint_file


class SessionCheckpointRecoveryTest(unittest.TestCase):
    def test_refused_session_change_leaves_same_revision_available(self):
        before = {
            "version": 1, "repository": "example/queue", "branch": "fixture",
            "sessionId": "fixture-one", "head": "a" * 40, "checkpointRevision": 0,
            "tasks": [{"id": "test", "state": "READY", "dependsOn": [],
                       "acceptance": ["fixture check"], "evidence": []}],
        }
        for replacement in ("fixture-two", None):
            with self.subTest(replacement=replacement), TemporaryDirectory() as work:
                path = Path(work) / "state.json"
                save_checkpoint_file(before, path)
                previous_bytes = path.read_bytes()
                change = deepcopy(before)
                change["checkpointRevision"] = 1
                if replacement is None:
                    change.pop("sessionId")
                else:
                    change["sessionId"] = replacement
                with self.assertRaisesRegex(ValueError, "Checkpoint identity changed: sessionId"):
                    save_checkpoint_file(change, path, expected_revision=0)
                self.assertEqual(path.read_bytes(), previous_bytes)
                self.assertEqual(load_checkpoint_file(path), before)
                after = deepcopy(before)
                after["checkpointRevision"] = 1
                save_checkpoint_file(after, path, expected_revision=0)
                self.assertEqual(load_checkpoint_file(path), after)


if __name__ == "__main__":
    unittest.main()
