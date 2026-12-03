"""Transfer already downloaded BrowserAct audio into a dedicated local inbox."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from autopilot.browseract_transfer import accept_local_transfer
from autopilot.browser_audio import reconcile_completed_download

class LocalTransferTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.transfer=self.root/"transfer"
        self.inbox=self.root/"inbox"
        self.transfer.mkdir()
        self.inbox.mkdir()
        self.data=b"audio transfer fixture"
        self.file=self.transfer/"voice.mp3"
        self.file.write_bytes(self.data)
        self.digest=hashlib.sha256(self.data).hexdigest()
        self.obs={"task_id":"93001","status":"finished","files_expires_at":3000,
            "download_files":[{"guid":"f1","file_name":"voice.mp3","file_size":len(self.data),
                "status":"completed","progress":100,"expires_at":2000}]}

    def accept(self,**kw):
        return accept_local_transfer("93001",self.obs,**{
            "selected_guid":"f1","transfer_dir":self.transfer,"inbox":self.inbox,
            "job_id":"job1","expected_sha256":self.digest,"authorized":True,
            "within_budget":True,"now_ms":1000,**kw})

    def test_exact_file_and_receipt(self):
        result=self.accept()
        self.assertEqual(result["action"],"LOCAL_DOWNLOAD_READY")
        self.assertEqual(result["remoteTaskId"],"93001")
        self.assertEqual(result["download"]["sha256"],self.digest)
        self.assertEqual((self.inbox/"voice.mp3").read_bytes(),self.data)
        self.assertEqual(self.file.read_bytes(),self.data)
        self.assertEqual(reconcile_completed_download(self.inbox,"voice.mp3",job_id="job1"),
                         result["download"])

    def test_denial_expiry_and_budget_no_side_effect(self):
        for kw,action in (({"authorized":False},"BLOCKED"),({"within_budget":False},"TIME_END"),
                          ({"now_ms":3000},"DOWNLOAD_EXPIRED"),({"selected_guid":"wrong"},"RECONCILE")):
            with self.subTest(kw=kw):
                result=self.accept(**kw,transfer_dir=self.root/"missing")
                self.assertEqual(result["action"],action)
                self.assertEqual(list(self.inbox.iterdir()),[])

    def test_bad_hash_no_file_or_receipt(self):
        with self.assertRaises(ValueError):
            self.accept(expected_sha256="b"*64)
        self.assertEqual(list(self.inbox.iterdir()),[])

    def test_bad_size_no_file_or_receipt(self):
        self.obs["download_files"][0]["file_size"]+=1
        with self.assertRaises(ValueError):
            self.accept()
        self.assertEqual(list(self.inbox.iterdir()),[])

    def test_existing_destination_or_marker_not_overwritten(self):
        for name in ("voice.mp3","job1.ready.json"):
            path=self.inbox/name
            path.write_bytes(b"existing")
            with self.assertRaises(FileExistsError): self.accept()
            self.assertEqual(path.read_bytes(),b"existing")
            path.unlink()

    def test_same_directory_rejected(self):
        with self.assertRaises(ValueError):
            self.accept(inbox=self.transfer)
        self.assertEqual(self.file.read_bytes(),self.data)

    def test_partial_or_symlink_source_rejected(self):
        partial=self.transfer/"voice.mp3.part"
        partial.write_bytes(b"partial")
        with self.assertRaises(ValueError): self.accept()
        partial.unlink()
        self.file.unlink()
        other=self.root/"other.mp3"
        other.write_bytes(self.data)
        self.file.symlink_to(other)
        with self.assertRaises(ValueError): self.accept()

    def test_marker_failure_preserves_completed_file_for_reconciliation(self):
        with patch("autopilot.browseract_transfer.record_completed_download",
                   side_effect=OSError("marker failure")):
            with self.assertRaises(OSError): self.accept()
        self.assertEqual((self.inbox/"voice.mp3").read_bytes(),self.data)
        self.assertFalse((self.inbox/"job1.ready.json").exists())
        with self.assertRaises(FileExistsError): self.accept()

    @unittest.skipUnless(__import__("os").name=="posix","POSIX permissions required")
    def test_local_artifact_and_receipt_permissions(self):
        import stat
        self.accept()
        for name in ("voice.mp3","job1.ready.json"):
            self.assertEqual(stat.S_IMODE((self.inbox/name).stat().st_mode),0o600)
