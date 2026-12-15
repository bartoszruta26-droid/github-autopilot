"""Regression cases for lossless checkpoint persistence."""
import tempfile
import unittest
from pathlib import Path

from autopilot.checkpoint import load_checkpoint_file, save_checkpoint_file


class CheckpointValues(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "state.json"
        self.original = {"tasks": [], "checkpointRevision": 0}
        save_checkpoint_file(self.original, self.path)

    def rejected(self, extra):
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            save_checkpoint_file({"tasks": [], "checkpointRevision": 1, "extra": extra},
                                 self.path, expected_revision=0)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(load_checkpoint_file(self.path), self.original)

    def test_numeric_key(self):
        self.rejected({1: "not a string"})

    def test_boolean_key(self):
        self.rejected([{"nested": {False: 1}}])

    def test_null_key(self):
        self.rejected({None: 2})

    def test_tuple_would_turn_into_list(self):
        self.rejected(("a", "b"))

    def test_circular_extension(self):
        items = []
        items.append(items)
        self.rejected(items)

    def test_shared_noncyclic_values(self):
        part = {"żółć": [None, False, 2.5, "🚲"]}
        state = {"tasks": [], "checkpointRevision": 1, "extra": [part, part]}
        save_checkpoint_file(state, self.path, expected_revision=0)
        self.assertEqual(load_checkpoint_file(self.path), state)

    def test_lone_surrogate_value_on_read(self):
        self.path.write_bytes(br'{"tasks":[],"extra":["\ud800"]}')
        with self.assertRaises(ValueError):
            load_checkpoint_file(self.path)

    def test_lone_surrogate_key_on_read(self):
        self.path.write_bytes(br'{"tasks":[],"\udfff":0}')
        with self.assertRaises(ValueError):
            load_checkpoint_file(self.path)

    def test_paired_surrogates(self):
        self.path.write_bytes(br'{"tasks":[],"extra":"\ud83d\udeb2"}')
        self.assertEqual(load_checkpoint_file(self.path)["extra"], "🚲")

    def test_retry_after_rejected_update(self):
        self.rejected([{"nested": (1,)}])
        revised = {"tasks": [], "checkpointRevision": 1}
        save_checkpoint_file(revised, self.path, expected_revision=0)
        self.assertEqual(load_checkpoint_file(self.path), revised)
