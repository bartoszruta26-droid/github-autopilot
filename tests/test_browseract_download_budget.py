"""One monotonic budget is shared across metadata and artifact reads."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from autopilot.browseract_download import fetch_selected_download, fetch_task_download, DownloadBudgetExpired

class Response(io.BytesIO):
    status=200
    headers={}

class DownloadBudgetTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.clock=0.0
        self.patch=patch("autopilot.browseract_download.time.monotonic",side_effect=lambda:self.clock)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.data=b"audio fixture"
        self.obs={"task_id":"task1","status":"finished",
            "download_files":[{"guid":"g1","file_name":"voice.mp3","file_size":len(self.data),
                "status":"completed","progress":100,"expires_at":9999999999999,
                "download_url":"https://storage.example.invalid/file?signature=secret"}]}

    def args(self,**kw):
        return {"selected_guid":"g1","transfer_dir":self.root,
                "approved_hosts":["storage.example.invalid"],"authorized":True,
                "within_budget":True,"budget_seconds":5,**kw}

    def test_metadata_consumes_shared_budget(self):
        def slow_metadata(*a,**kw):
            self.clock=5.0
            return self.obs
        with patch("autopilot.browseract_download._read_task_raw",side_effect=slow_metadata), \
             patch("autopilot.browseract_download.request.build_opener") as opener:
            with self.assertRaises(DownloadBudgetExpired):
                fetch_task_download("task1",api_key="test-key",**self.args())
            opener.assert_not_called()
        self.assertEqual(list(self.root.iterdir()),[])

    def test_storage_socket_timeout_capped_by_remaining_time(self):
        def metadata(*a,**kw):
            self.clock=3.0
            self.assertEqual(kw["timeout"],5)
            return self.obs
        with patch("autopilot.browseract_download._read_task_raw",side_effect=metadata), \
             patch("autopilot.browseract_download.request.build_opener") as opener:
            opener.return_value.open.return_value=Response(self.data)
            result=fetch_task_download("task1",api_key="test-key",**self.args(timeout=10))
            self.assertEqual(opener.return_value.open.call_args.kwargs["timeout"],2)
        self.assertEqual(result["action"],"TRANSFER_DOWNLOADED")

    def test_late_chunk_not_published(self):
        parent=self
        class Slow(Response):
            def read1(self,n):
                parent.clock=6
                return super().read1(n)
        with patch("autopilot.browseract_download.request.build_opener") as opener:
            opener.return_value.open.return_value=Slow(self.data)
            with self.assertRaises(DownloadBudgetExpired):
                fetch_selected_download("task1",self.obs,**self.args())
        self.assertEqual(list(self.root.iterdir()),[])

    def test_invalid_budget_no_network(self):
        for value in (0,True,301,1.5):
            with patch("autopilot.browseract_download.request.build_opener") as opener:
                with self.assertRaises(ValueError):
                    fetch_selected_download("task1",self.obs,**self.args(budget_seconds=value))
                opener.assert_not_called()
