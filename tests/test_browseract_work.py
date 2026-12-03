"""Correlate a selected BrowserAct file with the exact pending Work operation."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from autopilot.browseract_work import bind_download, complete_bound_transfer
from autopilot.browser_work import browser_work_decision
from test_browser_work import pending, packet, options

class BoundTransferTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.transfer=self.root/"transfer"
        self.inbox=self.root/"inbox"
        self.transfer.mkdir()
        self.inbox.mkdir()
        self.data=b"selected audio fixture"
        (self.transfer/"voice.mp3").write_bytes(self.data)
        self.packet=pending()
        self.binding=bind_download(self.packet,remote_task_id="task1",selected_guid="g1",
                    observed_job_id="lesson-01",observed_response_id="response-123",**options())
        self.observation={"task_id":"task1","status":"finished","download_files":[
            {"guid":"g1","file_name":"voice.mp3","file_size":len(self.data),
             "status":"completed","progress":100,"expires_at":2000}]}
        self.result={"action":"TRANSFER_DOWNLOADED","remoteTaskId":"task1","status":"finished",
            "download":{"guid":"g1","file":"voice.mp3","bytes":len(self.data)},
            "sha256":hashlib.sha256(self.data).hexdigest(),"observedAtMs":1000,
            "observation":self.observation}

    def complete(self,**kw):
        args={"packet":self.packet,"binding":self.binding,"transfer_result":self.result,
              "transfer_dir":self.transfer,"inbox":self.inbox,**options(),**kw}
        return complete_bound_transfer(**args)

    def test_exact_binding_creates_handoff_receipt(self):
        receipt=self.complete()
        self.assertEqual(receipt["jobId"],"lesson-01")
        self.assertEqual(receipt["responseId"],"response-123")
        self.assertEqual(receipt["remoteTaskId"],"task1")
        self.assertEqual(receipt["remoteDownloadGuid"],"g1")
        self.assertEqual(receipt["download"]["sha256"],self.result["sha256"])
        self.assertEqual(browser_work_decision(self.packet,receipt=receipt,**options())["action"],"EXPORT_AUDIO")

    def test_binding_requires_observed_matching_identity(self):
        for change in ({"observed_job_id":"wrong"},{"observed_response_id":"wrong"},
                       {"remote_task_id":"../bad"},{"selected_guid":None}):
            args={"remote_task_id":"task1","selected_guid":"g1","observed_job_id":"lesson-01",
                  "observed_response_id":"response-123",**options(),**change}
            with self.assertRaises(ValueError): bind_download(self.packet,**args)

    def test_binding_requires_pending_state(self):
        with self.assertRaises(ValueError):
            bind_download(packet(),remote_task_id="task1",selected_guid="g1",
                observed_job_id="lesson-01",observed_response_id="response-123",**options())

    def test_wrong_binding_never_copies(self):
        for key,value in (("jobId","other"),("responseId","other"),("head","b"*40),
                          ("revision",5),("operationKey","other")):
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.complete(binding={**self.binding,key:value})
            self.assertEqual(list(self.inbox.iterdir()),[])

    def test_wrong_remote_task_or_guid_never_copies(self):
        for change in ({"remoteTaskId":"other"},{"download":{**self.result["download"],"guid":"other"}},
                       {"action":"POLL_EXISTING"}):
            with self.assertRaises(ValueError): self.complete(transfer_result={**self.result,**change})
            self.assertEqual(list(self.inbox.iterdir()),[])

    def test_denial_stale_and_expiry_prevent_copy(self):
        for obs in ({"scope_authorized":False},{"observed_revision":5},{"within_budget":False}):
            with self.assertRaises(ValueError): self.complete(**obs)
            self.assertEqual(list(self.inbox.iterdir()),[])

    def test_observation_size_mismatch_never_copies(self):
        self.result["download"]["bytes"]+=1
        with self.assertRaises(ValueError): self.complete()
        self.assertEqual(list(self.inbox.iterdir()),[])

    def test_existing_receipt_not_replayed(self):
        self.complete()
        with self.assertRaises(FileExistsError): self.complete()
