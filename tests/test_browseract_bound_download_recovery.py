"""Recover the persisted download result before creating a Work receipt."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from autopilot.browseract_work import (bind_download, fetch_bound_transfer,
    recover_bound_download, complete_bound_transfer)
from test_browser_work import pending, options

class Response(io.BytesIO):
    status=200
    headers={}

class BoundDownloadRecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.transfer=self.root/"transfer"
        self.inbox=self.root/"inbox"
        self.transfer.mkdir()
        self.inbox.mkdir()
        self.packet=pending()
        self.binding=bind_download(self.packet,remote_task_id="task1",selected_guid="g1",
                  observed_job_id="lesson-01",observed_response_id="response-123",**options())
        self.data=b"fixture audio"
        self.obs={"task_id":"task1","status":"finished","download_files":[
            {"guid":"g1","file_name":"voice.mp3","file_size":len(self.data),
             "status":"completed","progress":100,"expires_at":9999999999999,
             "download_url":"https://storage.example.invalid/file?secret=value"}]}

    def download(self):
        api=MagicMock()
        api.open.return_value=Response(json.dumps(self.obs).encode())
        storage=MagicMock()
        storage.open.return_value=Response(self.data)
        with patch("urllib.request.build_opener",side_effect=[api,storage]):
            return fetch_bound_transfer(self.packet,self.binding,api_key="test-key",
                transfer_dir=self.transfer,approved_hosts=["storage.example.invalid"],**options())

    def recover(self,**kw):
        return recover_bound_download(**{"packet":self.packet,"binding":self.binding,
                        "transfer_dir":self.transfer,**options(),**kw})

    def test_recover_after_lost_return_and_complete_receipt(self):
        expected=self.download()
        with patch("urllib.request.build_opener") as network:
            result=self.recover()
            self.assertEqual(result,expected)
            receipt=complete_bound_transfer(self.packet,self.binding,result,
                transfer_dir=self.transfer,inbox=self.inbox,**options())
            self.assertEqual(receipt["responseId"],self.packet["responseId"])
            self.assertEqual((self.inbox/"voice.mp3").read_bytes(),self.data)
            network.assert_not_called()

    def test_missing_evidence_does_not_infer_completion(self):
        (self.transfer/"voice.mp3").write_bytes(self.data)
        with self.assertRaises(FileNotFoundError): self.recover()

    def test_binding_and_scope_revalidated_before_disk_read(self):
        self.download()
        with patch("autopilot.browseract_work.recover_download_evidence") as read:
            for kw in ({"scope_authorized":False},{"observed_revision":5},{"within_budget":False},
                      {"binding":{**self.binding,"responseId":"wrong"}}):
                with self.subTest(kw=kw),self.assertRaises(ValueError): self.recover(**kw)
            read.assert_not_called()
