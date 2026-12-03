"""Two-step authenticated metadata and credential-free signed file GET."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from autopilot.browseract_download import fetch_task_download
from autopilot.browseract_client import BrowserActReadError

class Response(io.BytesIO):
    status=200
    headers={}

class TaskDownloadTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.data=b"audio fixture"
        self.obs={"task_id":"task1","status":"finished","private":"never expose",
                  "download_files":[{"guid":"g1","file_name":"voice.mp3","file_size":len(self.data),
                  "status":"completed","progress":100,"expires_at":9999999999999,
                  "download_url":"https://storage.example.invalid/file?signature=secret"}]}
        self.api=MagicMock()
        self.storage=MagicMock()
        self.storage.open.return_value=Response(self.data)

    def call(self,**kw):
        self.api.open.return_value=Response(json.dumps(self.obs).encode())
        with patch("urllib.request.build_opener",side_effect=[self.api,self.storage]) as builder:
            result=fetch_task_download("task1",**{"selected_guid":"g1","api_key":"test-key",
                "transfer_dir":self.root,"approved_hosts":["storage.example.invalid"],
                "authorized":True,"within_budget":True,**kw})
        return result

    def test_api_credential_never_reaches_storage(self):
        result=self.call()
        self.assertEqual(result["action"],"TRANSFER_DOWNLOADED")
        api_req=self.api.open.call_args.args[0]
        storage_req=self.storage.open.call_args.args[0]
        self.assertEqual(api_req.full_url,"https://api.browseract.com/v3/bots/runs/task1")
        self.assertEqual(api_req.get_header("Authorization"),"Bearer test-key")
        self.assertIsNone(storage_req.get_header("Authorization"))
        self.assertNotIn("signature",str(result))
        self.assertNotIn("private",str(result))
        self.assertEqual((self.root/"voice.mp3").read_bytes(),self.data)

    def test_no_network_without_scope_budget_or_guid(self):
        for kw,err in (({"authorized":False},PermissionError),
                       ({"within_budget":False},TimeoutError),
                       ({"selected_guid":None},ValueError),
                       ({"approved_hosts":[]},ValueError)):
            with self.subTest(kw=kw),self.assertRaises(err): self.call(**kw)
        self.api.open.assert_not_called()
        self.storage.open.assert_not_called()

    def test_remote_not_ready_no_storage(self):
        self.obs["status"]="running"
        self.assertEqual(self.call()["action"],"POLL_EXISTING")
        self.storage.open.assert_not_called()

    def test_mismatched_task_never_downloads(self):
        self.obs["task_id"]="other"
        with self.assertRaises(BrowserActReadError): self.call()
        self.storage.open.assert_not_called()
