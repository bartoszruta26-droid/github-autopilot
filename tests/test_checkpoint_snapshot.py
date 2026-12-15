"""Simulate caller edits and interrupted local checkpoint replacement."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from autopilot import checkpoint as cp


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "state.json"
        self.old = {"tasks": [], "checkpointRevision": 0}
        cp.save_checkpoint_file(self.old, self.path)
        self.next = {"tasks": [], "checkpointRevision": 1, "extra": [{"items": [1]}]}

    def save(self):
        return cp.save_checkpoint_file(self.next, self.path, expected_revision=0)

    def test_revision_changed_by_caller_during_write(self):
        create = tempfile.NamedTemporaryFile

        def edit(**kwargs):
            self.next["checkpointRevision"] = 9
            return create(**kwargs)

        with patch.object(cp.tempfile, "NamedTemporaryFile", edit):
            snapshot = self.save()
        self.assertEqual(snapshot["checkpointRevision"], 1)
        self.assertEqual(cp.load_checkpoint_file(self.path), snapshot)

    def test_nested_caller_edit_after_validation(self):
        create = tempfile.NamedTemporaryFile

        def edit(**kwargs):
            self.next["tasks"].append({"invalid": True})
            self.next["extra"][0]["items"].append(2)
            return create(**kwargs)

        with patch.object(cp.tempfile, "NamedTemporaryFile", edit):
            self.save()
        saved = cp.load_checkpoint_file(self.path)
        self.assertEqual(saved["tasks"], [])
        self.assertEqual(saved["extra"][0]["items"], [1])

    def test_result_independent_from_caller(self):
        saved = self.save()
        self.next["extra"].clear()
        self.assertEqual(saved, cp.load_checkpoint_file(self.path))

    def verify_rollback(self):
        self.assertEqual(cp.load_checkpoint_file(self.path), self.old)
        self.assertEqual({p.name for p in self.path.parent.iterdir()}, {"state.json", "state.json.lock"})
        self.assertEqual(self.save(), self.next)

    def test_temporary_file_failure(self):
        with patch.object(cp.tempfile, "NamedTemporaryFile", side_effect=OSError), self.assertRaises(OSError):
            self.save()
        self.verify_rollback()

    def test_partial_serialization_failure(self):
        def partial(obj, handle, **kwargs):
            handle.write("{")
            raise OSError("interrupted")

        with patch.object(cp.json, "dump", partial), self.assertRaises(OSError):
            self.save()
        self.verify_rollback()

    def test_file_sync_failure(self):
        with patch.object(cp.os, "fsync", side_effect=OSError), self.assertRaises(OSError):
            self.save()
        self.verify_rollback()

    def test_replace_failure(self):
        with patch.object(cp.os, "replace", side_effect=OSError), self.assertRaises(OSError):
            self.save()
        self.verify_rollback()

    def test_directory_sync_failure_requires_reconciliation(self):
        with patch.object(cp.os, "fsync", side_effect=[None, OSError]), self.assertRaises(OSError):
            self.save()
        self.assertEqual(cp.load_checkpoint_file(self.path), self.next)
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.save()

    def test_overlapping_writer_cannot_publish(self):
        from autopilot.concurrency import ResourceBusy, exclusive_file_lock
        with exclusive_file_lock(self.path), self.assertRaises(ResourceBusy):
            self.save()
        self.verify_rollback()

    def test_nonfinite_extension_keeps_old_revision(self):
        self.next["bad"] = float("nan")
        with self.assertRaises(ValueError):
            self.save()
        del self.next["bad"]
        self.verify_rollback()
