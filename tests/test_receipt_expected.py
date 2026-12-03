"""Compare transfer evidence before committing a completion marker."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from autopilot.browser_audio import record_completed_download, reconcile_completed_download

class ExpectedReceiptTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.source=self.root/"voice.mp3"
        self.data=b"verified transfer"
        self.source.write_bytes(self.data)
        self.digest=hashlib.sha256(self.data).hexdigest()

    def record(self,**kw):
        return record_completed_download(self.root,self.source.name,job_id="job1",**kw)

    def test_exact_evidence(self):
        info=self.record(expected_bytes=len(self.data),expected_sha256=self.digest)
        self.assertEqual(info["sha256"],self.digest)
        self.assertEqual(reconcile_completed_download(self.root,self.source.name,job_id="job1"),info)

    def test_mismatch_never_creates_receipt(self):
        for kw in ({"expected_bytes":1},{"expected_sha256":"a"*64}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.record(**kw)
            self.assertFalse((self.root/"job1.ready.json").exists())
            self.assertEqual(self.source.read_bytes(),self.data)

    def test_invalid_expected_values(self):
        for kw in ({"expected_bytes":True},{"expected_bytes":0},{"expected_bytes":2**29},
                   {"expected_sha256":"invalid"},{"expected_sha256":1}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.record(**kw)
            self.assertFalse((self.root/"job1.ready.json").exists())
