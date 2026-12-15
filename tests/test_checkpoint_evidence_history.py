"""Persist verification evidence without replacing older observations."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autopilot.checkpoint import load_checkpoint_file, save_checkpoint_file


class CheckpointEvidenceHistoryTests(unittest.TestCase):
    def test_digest_replacement_does_not_consume_revision_but_append_does(self):
        old = {
            "version": 1, "checkpointRevision": 0, "repository": "demo/example",
            "branch": "work", "head": "a" * 40,
            "tasks": [{
                "id": "verify", "state": "VERIFY", "dependsOn": [],
                "acceptance": ["compare synthetic snapshot"],
                "evidence": ["fixture commit read", "fixture tree read"],
                "operationKey": "synthetic-op", "commitSha": "b" * 40,
            }],
        }
        with TemporaryDirectory() as work:
            path = Path(work) / "checkpoint.json"
            save_checkpoint_file(old, path)
            previous = path.read_bytes()
            rejection = deepcopy(old)
            rejection["checkpointRevision"] = 1
            rejection["tasks"][0]["evidence"][1] = "different fixture tree"
            with self.assertRaisesRegex(ValueError, "Execution evidence cannot be removed"):
                save_checkpoint_file(rejection, path, expected_revision=0)
            self.assertEqual(path.read_bytes(), previous)
            self.assertEqual(load_checkpoint_file(path), old)

            good = deepcopy(load_checkpoint_file(path))
            good["checkpointRevision"] = 1
            good["tasks"][0]["evidence"] = [
                "fixture tree read", "fixture commit read", "fixture result read",
            ]
            save_checkpoint_file(good, path, expected_revision=0)
            self.assertEqual(load_checkpoint_file(path), good)
