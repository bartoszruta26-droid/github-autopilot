"""Read-only recovery of browser completion receipts after uncertain writes."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from autopilot.browser_audio import (record_completed_download,
    reconcile_completed_download, wait_for_receipt)

class ReceiptRecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.source=self.root/"voice.mp3"
        self.source.write_bytes(b"fixture")
        self.job="lesson-01"
        self.marker=self.root/(self.job+".ready.json")

    def verify(self, name="voice.mp3"):
        return reconcile_completed_download(self.root,name,job_id=self.job)

    def test_existing_receipt_is_reused_without_writes(self):
        expected=record_completed_download(self.root,self.source.name,job_id=self.job)
        before=self.marker.stat()
        self.assertEqual(self.verify(),expected)
        self.assertEqual(self.verify(),expected)
        self.assertEqual(self.marker.stat().st_mtime_ns,before.st_mtime_ns)
        self.assertEqual(self.marker.stat().st_ino,before.st_ino)

    def test_missing_receipt_does_not_create_one(self):
        with self.assertRaises(FileNotFoundError):
            self.verify()
        self.assertFalse(self.marker.exists())

    def test_wrong_filename_and_changed_source(self):
        record_completed_download(self.root,self.source.name,job_id=self.job)
        with self.assertRaises(ValueError):
            self.verify("other.mp3")
        self.source.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.verify()

    def test_partial_download_not_reconciled(self):
        record_completed_download(self.root,self.source.name,job_id=self.job)
        (self.root/"voice.mp3.part").write_bytes(b"pending")
        with self.assertRaises(ValueError):
            self.verify()

    def test_duplicate_keys_rejected_in_both_paths(self):
        info=record_completed_download(self.root,self.source.name,job_id=self.job)
        raw=json.dumps(info)
        self.marker.write_text(raw[:-1]+',"jobId":"lesson-01"}')
        for action in (self.verify,lambda:wait_for_receipt(self.root,self.job,timeout=1)):
            with self.assertRaises(ValueError):
                action()

    def test_symlink_marker_rejected(self):
        other=self.root/"other.json"
        other.write_text("{}")
        self.marker.symlink_to(other)
        with self.assertRaises(ValueError):
            self.verify()

    def test_invalid_or_oversized_marker_rejected(self):
        for value in ("not json", " "*8193):
            self.marker.write_text(value)
            with self.assertRaises(ValueError):
                self.verify()
