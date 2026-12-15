"""Invalid local dependency edits cannot consume a checkpoint revision."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autopilot.checkpoint import load_checkpoint_file, save_checkpoint_file


def task(name, dependencies):
    return {"id": name, "state": "READY", "dependsOn": dependencies,
            "acceptance": ["synthetic check"], "evidence": []}


class CheckpointGraphRecoveryTest(unittest.TestCase):
    def test_invalid_graph_keeps_old_bytes_and_allows_corrected_same_revision(self):
        base = {"version": 1, "repository": "demo/example", "branch": "work",
                "head": "a"*40, "checkpointRevision": 0,
                "tasks": [task("first", []), task("second", ["first"])]}
        with TemporaryDirectory() as temp:
            path = Path(temp) / "queue.json"
            save_checkpoint_file(base, path)
            before = path.read_bytes()
            filenames = set(Path(temp).iterdir())
            for bad_edge, error in ((["second"], "Dependency cycle"),
                                    (["unknown"], "Unknown dependencies"),
                                    (["first"], "Dependency cycle")):
                with self.subTest(edge=bad_edge):
                    invalid = deepcopy(base)
                    invalid["checkpointRevision"] = 1
                    invalid["tasks"][0]["dependsOn"] = bad_edge
                    with self.assertRaisesRegex(ValueError, error):
                        save_checkpoint_file(invalid, path, expected_revision=0)
                    self.assertEqual(path.read_bytes(), before)
                    self.assertEqual(load_checkpoint_file(path), base)
                    self.assertEqual(set(Path(temp).iterdir()), filenames)
            fixed = deepcopy(base)
            fixed["checkpointRevision"] = 1
            fixed["tasks"].append(task("third", ["second"]))
            save_checkpoint_file(fixed, path, expected_revision=0)
            self.assertEqual(load_checkpoint_file(path), fixed)
