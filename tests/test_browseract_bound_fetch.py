"""Gate actual network transfer on an exact saved Work binding."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from autopilot.browseract_work import bind_download, fetch_bound_transfer
from test_browser_work import pending, options

class FetchBoundTransferTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.packet=pending()
        self.binding=bind_download(self.packet,remote_task_id="task1",selected_guid="g1",
                    observed_job_id="lesson-01",observed_response_id="response-123",**options())
        self.patch=patch("autopilot.browseract_work.fetch_task_download")
        self.fetch=self.patch.start()
        self.addCleanup(self.patch.stop)
        self.fetch.return_value={"action":"POLL_EXISTING","remoteTaskId":"task1"}

    def call(self,**kw):
        return fetch_bound_transfer(**{"packet":self.packet,"binding":self.binding,
            "api_key":"test-key","transfer_dir":self.root,
            "approved_hosts":["storage.example.invalid"],"budget_seconds":15,
            **options(),**kw})

    def test_exact_binding_selects_only_bound_remote_task(self):
        self.assertEqual(self.call()["action"],"POLL_EXISTING")
        self.fetch.assert_called_once_with("task1",selected_guid="g1",api_key="test-key",
            transfer_dir=self.root,approved_hosts=["storage.example.invalid"],
            authorized=True,within_budget=True,timeout=10,budget_seconds=15)

    def test_stale_mismatched_or_denied_never_requests(self):
        for kw in ({"scope_authorized":False},{"within_budget":False},{"observed_revision":5},
                   {"binding":{**self.binding,"jobId":"other"}}):
            with self.subTest(kw=kw),self.assertRaises(ValueError): self.call(**kw)
        self.fetch.assert_not_called()

    def test_platform_confirmation_required(self):
        with self.assertRaises(PermissionError):
            self.call(platform_confirmation_required=True)
        self.fetch.assert_not_called()

    def test_nonempty_transfer_directory_requires_reconciliation(self):
        (self.root/"voice.mp3").write_bytes(b"existing")
        with self.assertRaises(FileExistsError): self.call()
        self.fetch.assert_not_called()

    def test_no_second_fetch_after_local_artifact(self):
        self.call()
        (self.root/"voice.mp3").write_bytes(b"complete")
        with self.assertRaises(FileExistsError): self.call()
        self.assertEqual(self.fetch.call_count,1)
