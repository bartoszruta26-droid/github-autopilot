"""Recover completed local BrowserAct transfers after a marker failure."""
import unittest
from unittest.mock import patch
from test_browseract_transfer import LocalTransferTests as _Fixture
from autopilot.browseract_transfer import recover_local_transfer

class LocalTransferRecoveryTests(unittest.TestCase):
    setUp = _Fixture.setUp
    accept = _Fixture.accept
    def recover(self,**kw):
        return recover_local_transfer("93001",self.obs,**{
            "selected_guid":"f1","inbox":self.inbox,"job_id":"job1",
            "expected_sha256":self.digest,"authorized":True,"within_budget":True,
            "observed_at_ms":1000,**kw})

    def test_existing_transfer_recovered_read_only(self):
        original=self.accept()
        marker=self.inbox/"job1.ready.json"
        before=marker.stat().st_mtime_ns
        result=self.recover()
        self.assertTrue(result["recovered"])
        self.assertEqual(result["download"],original["download"])
        self.assertEqual(marker.stat().st_mtime_ns,before)

    def test_missing_transfer_never_copies(self):
        self.assertEqual(self.recover(record_missing=True)["action"],"RECONCILE_TRANSFER")
        self.assertEqual(list(self.inbox.iterdir()),[])

    def test_missing_marker_requires_explicit_recording(self):
        with patch("autopilot.browseract_transfer.record_completed_download",
                   side_effect=OSError("marker failure")):
            with self.assertRaises(OSError): self.accept()
        self.assertEqual(self.recover()["action"],"RECONCILE_RECEIPT")
        self.assertFalse((self.inbox/"job1.ready.json").exists())
        self.assertEqual(self.recover(record_missing=True)["action"],"LOCAL_DOWNLOAD_READY")

    def test_wrong_bytes_never_recovered(self):
        self.accept()
        (self.inbox/"voice.mp3").write_bytes(b"tampered")
        with self.assertRaises(ValueError): self.recover(record_missing=True)

    def test_scope_and_budget_respected(self):
        self.assertEqual(self.recover(authorized=False)["action"],"BLOCKED")
        self.assertEqual(self.recover(within_budget=False)["action"],"TIME_END")

    def test_historical_expiry_cannot_be_used_for_new_transfer(self):
        self.accept()
        self.assertEqual(self.recover(observed_at_ms=3000)["action"],"DOWNLOAD_EXPIRED")
        self.assertEqual(self.recover()["action"],"LOCAL_DOWNLOAD_READY")

# Do not expose imported TestCase class to unittest discovery.
del _Fixture
