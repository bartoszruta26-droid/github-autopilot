"""Recover the exact bound Work receipt without replaying transfer."""
import unittest
from unittest.mock import patch
import test_browseract_work as fixture
from autopilot.browseract_work import recover_bound_transfer
from autopilot.browser_work import browser_work_decision
from test_browser_work import options

class BoundRecoveryTests(unittest.TestCase):
    setUp=fixture.BoundTransferTests.setUp
    complete=fixture.BoundTransferTests.complete

    def recover(self,**kw):
        return recover_bound_transfer(**{"packet":self.packet,"binding":self.binding,
            "transfer_result":self.result,"inbox":self.inbox,**options(),**kw})

    def test_existing_receipt_recovers_without_network_or_copy(self):
        expected=self.complete()
        with patch("autopilot.browseract_work.accept_local_transfer") as copy, \
             patch("autopilot.browseract_work.fetch_task_download") as fetch:
            result=self.recover()
            self.assertEqual(result["action"],"LOCAL_DOWNLOAD_READY")
            self.assertEqual(result["receipt"],expected)
            self.assertTrue(result["recovered"])
            copy.assert_not_called()
            fetch.assert_not_called()

    def test_missing_local_file_requires_reconciliation(self):
        self.assertEqual(self.recover(record_missing=True)["action"],"RECONCILE_TRANSFER")
        self.assertEqual(list(self.inbox.iterdir()),[])

    def test_missing_marker_requires_explicit_record(self):
        self.complete()
        marker=self.inbox/"lesson-01.ready.json"
        marker.unlink()
        self.assertEqual(self.recover()["action"],"RECONCILE_RECEIPT")
        self.assertFalse(marker.exists())
        result=self.recover(record_missing=True)
        self.assertEqual(browser_work_decision(self.packet,receipt=result["receipt"],**options())["action"],"EXPORT_AUDIO")

    def test_wrong_local_bytes_rejected(self):
        self.complete()
        (self.inbox/"voice.mp3").write_bytes(b"tampered")
        with self.assertRaises(ValueError): self.recover(record_missing=True)

    def test_stale_binding_rejected(self):
        with self.assertRaises(ValueError): self.recover(observed_revision=5)
        self.assertEqual(list(self.inbox.iterdir()),[])
