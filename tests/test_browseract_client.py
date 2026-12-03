"""Mocked network boundary tests; no real BrowserAct account is contacted."""
import io
from http.client import BadStatusLine, IncompleteRead
from urllib.request import ProxyHandler
import json
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError
from autopilot.browseract_client import read_task, BrowserActReadError, _NoRedirect
from autopilot.browseract import reconcile_task

class BrowserActClientTests(unittest.TestCase):
    def setUp(self):
        self.open=MagicMock()
        self.response=MagicMock()
        self.response.status=200
        self.open.return_value.__enter__.return_value=self.response
        self.mock=patch("autopilot.browseract_client.request.build_opener")
        self.builder=self.mock.start()
        self.addCleanup(self.mock.stop)
        self.builder.return_value.open=self.open

    def read(self, **kw):
        return read_task("93001",**{"api_key":"test-key","authorized":True,
                                   "within_budget":True,**kw})

    def payload(self, value):
        self.response.read.return_value=json.dumps(value).encode()

    def test_exact_status_get_and_no_redirect_handler(self):
        self.payload({"task_id":"93001","status":"running","secret":"discard"})
        self.assertEqual(self.read(),{"task_id":"93001","status":"running"})
        req=self.open.call_args.args[0]
        self.assertEqual(req.full_url,"https://api.browseract.com/v3/bots/runs/93001/status")
        self.assertEqual(req.get_method(),"GET")
        self.assertEqual(req.get_header("Authorization"),"Bearer test-key")
        self.assertEqual(self.open.call_args.kwargs["timeout"],10)
        self.assertIsInstance(self.builder.call_args.args[0],_NoRedirect)
        self.assertIsInstance(self.builder.call_args.args[1],ProxyHandler)
        self.assertEqual(self.builder.call_args.args[1].proxies,{})

    def test_details_minimized_and_classifiable(self):
        self.payload({"task_id":"93001","status":"finished","files_expires_at":3000,
            "input":{"private":"discard"},"live_url_info":{"live_url":"discard"},
            "download_files":[{"guid":"f1","file_name":"voice.mp3","file_size":128,
            "status":"completed","progress":100,"expires_at":2000,"download_url":"discard"}]})
        result=self.read(details=True)
        self.assertNotIn("discard",str(result))
        self.assertEqual(self.open.call_args.args[0].full_url,
            "https://api.browseract.com/v3/bots/runs/93001")
        self.assertEqual(reconcile_task("93001",result,authorized=True,within_budget=True,
            selected_guid="f1",now_ms=1000)["action"],"FETCH_SELECTED_DOWNLOAD")

    def test_no_network_without_scope_or_budget(self):
        with self.assertRaises(PermissionError): self.read(authorized=False)
        with self.assertRaises(TimeoutError): self.read(within_budget=False)
        self.builder.assert_not_called()

    def test_invalid_key_timeout_or_flags_no_network(self):
        for kw in ({"api_key":"bad\nheader"},{"api_key":""},{"timeout":0},
                   {"timeout":31},{"timeout":True},{"details":1}):
            with self.assertRaises(ValueError): self.read(**kw)
        self.builder.assert_not_called()

    def test_invalid_task_path(self):
        with self.assertRaises(ValueError):
            read_task("../x",api_key="test-key",authorized=True,within_budget=True)
        self.builder.assert_not_called()

    def test_rejects_mismatched_response(self):
        self.payload({"task_id":"other","status":"finished"})
        with self.assertRaises(BrowserActReadError): self.read()

    def test_bad_json_duplicate_keys_and_large_response(self):
        for raw in (b"not json",b'{"task_id":"93001","status":"running","status":"finished"}',
                    b" "* (1024*1024+1)):
            self.response.read.return_value=raw
            with self.assertRaises(BrowserActReadError): self.read()

    def test_http_failure_does_not_retry_or_leak_body(self):
        self.open.side_effect=HTTPError("https://api.browseract.com",302,
            "private",{},io.BytesIO(b"secret"))
        with self.assertRaisesRegex(BrowserActReadError,"BrowserAct HTTP status 302"):
            self.read()
        self.assertEqual(self.open.call_count,1)

    def test_transport_failure_sanitized(self):
        self.open.side_effect=URLError("test-key private")
        with self.assertRaisesRegex(BrowserActReadError,"BrowserAct transport failed"):
            self.read()
        self.assertEqual(self.open.call_count,1)

    def test_no_redirect(self):
        self.assertIsNone(_NoRedirect().redirect_request(None,None,302,"",{},"https://example.invalid"))

    def test_http_protocol_errors_are_sanitized(self):
        for exc in (BadStatusLine("private-token"),IncompleteRead(b"private-payload",10)):
            self.open.side_effect=exc
            with self.subTest(exc=type(exc).__name__),self.assertRaisesRegex(
                    BrowserActReadError,"^BrowserAct transport failed$") as caught:
                self.read()
            self.assertTrue(caught.exception.__suppress_context__)
