"""Offline contract tests of selected, explicitly authorized HTTPS downloads."""
import hashlib
from http.client import BadStatusLine, IncompleteRead
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from autopilot.browseract_download import fetch_selected_download, DownloadError

class Response(io.BytesIO):
    status=200
    headers={}

class DownloadTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.data=b"test audio data"
        self.row={"guid":"g1","file_name":"voice.mp3","file_size":len(self.data),
                  "status":"completed","progress":100,"expires_at":9999999999999,
                  "download_url":"https://storage.example.invalid/file?signature=secret"}
        self.obs={"task_id":"t1","status":"finished","download_files":[self.row]}
        self.patch=patch("autopilot.browseract_download.request.build_opener")
        self.builder=self.patch.start()
        self.addCleanup(self.patch.stop)
        self.open=self.builder.return_value.open
        self.open.return_value=Response(self.data)

    def fetch(self,**kw):
        return fetch_selected_download("t1",self.obs,**{
            "selected_guid":"g1","transfer_dir":self.root,
            "approved_hosts":["storage.example.invalid"],"authorized":True,
            "within_budget":True,"timeout":5,**kw})

    def test_selected_file_and_no_credential_forwarding(self):
        result=self.fetch()
        self.assertEqual(result["action"],"TRANSFER_DOWNLOADED")
        self.assertEqual(result["sha256"],hashlib.sha256(self.data).hexdigest())
        self.assertEqual((self.root/"voice.mp3").read_bytes(),self.data)
        req=self.open.call_args.args[0]
        self.assertEqual(req.get_method(),"GET")
        self.assertIsNone(req.get_header("Authorization"))
        self.assertIsNone(req.get_header("Cookie"))
        self.assertNotIn("signature",str(result))

    def test_denial_and_expiry_no_request(self):
        self.assertEqual(self.fetch(authorized=False)["action"],"BLOCKED")
        self.assertEqual(self.fetch(within_budget=False)["action"],"TIME_END")
        self.row["expires_at"]=1
        self.assertEqual(self.fetch()["action"],"DOWNLOAD_EXPIRED")
        self.open.assert_not_called()

    def test_unapproved_or_unsafe_url_no_request(self):
        for url in ("http://storage.example.invalid/file","https://evil.invalid/file",
                    "https://storage.example.invalid@evil.invalid/file",
                    "https://storage.example.invalid:444/file",
                    "https://storage.example.invalid/file#fragment",
                    "https://storage.example.invalid.evil.invalid/file"):
            self.row["download_url"]=url
            with self.subTest(url=url),self.assertRaises(DownloadError): self.fetch()
        self.open.assert_not_called()

    def test_no_overwrite(self):
        dest=self.root/"voice.mp3"
        dest.write_bytes(b"old")
        with self.assertRaises(FileExistsError): self.fetch()
        self.assertEqual(dest.read_bytes(),b"old")
        self.open.assert_not_called()

    def test_truncated_or_oversize_body_not_published(self):
        for data in (b"short",self.data+b"extra"):
            self.open.return_value=Response(data)
            with self.assertRaises(DownloadError): self.fetch()
            self.assertEqual(list(self.root.iterdir()),[])

    def test_non_success_status_not_published(self):
        response=Response(self.data)
        response.status=206
        self.open.return_value=response
        with self.assertRaises(DownloadError): self.fetch()
        self.assertEqual(list(self.root.iterdir()),[])

    def test_timeout_and_transport_error_sanitized(self):
        self.open.side_effect=OSError("signature=secret")
        with self.assertRaisesRegex(DownloadError,"Transfer failed"):
            self.fetch()
        self.assertEqual(list(self.root.iterdir()),[])

    def test_protocol_errors_are_sanitized_and_staging_removed(self):
        for exc in (BadStatusLine("private-signed-url"),IncompleteRead(b"private-bytes",10)):
            self.open.side_effect=exc
            with self.subTest(exc=type(exc).__name__),self.assertRaisesRegex(
                    DownloadError,"^Transfer failed$") as caught:
                self.fetch()
            self.assertTrue(caught.exception.__suppress_context__)
            self.assertEqual(list(self.root.iterdir()),[])

    def test_invalid_storage_host_allowlist_rejected_before_network(self):
        for host in ("127.0.0.1","169.254.169.254","0x7f.0.0.0x1","127.0.0.0x1","0177.0.0.01",
                     "example..com","-host.example","host-.example",
                     "host.local","host.internal","*.example.com","host.example.",
                     "a"*64+".example","localhost"):
            self.row["download_url"]="https://"+host+"/file"
            with self.subTest(host=host),self.assertRaises((ValueError,DownloadError)):
                self.fetch(approved_hosts=[host])
        self.open.assert_not_called()

    def test_rejects_non_ascii_or_oversized_allowlists(self):
        for hosts in (["żółć.example"],["storage.example.invalid"]*65,["a"*254+".example"]):
            with self.subTest(hosts=hosts),self.assertRaises(ValueError):
                self.fetch(approved_hosts=hosts)
        self.open.assert_not_called()

    def test_persisted_evidence_recovers_without_http(self):
        from autopilot.browseract_download import recover_download_evidence
        result=self.fetch()
        marker=self.root/".browseract-transfer.json"
        self.assertTrue(marker.exists())
        self.assertNotIn("signature",marker.read_text())
        self.assertEqual(recover_download_evidence("t1",selected_guid="g1",
            transfer_dir=self.root,authorized=True,within_budget=True),result)
        self.assertEqual(self.open.call_count,1)
        with self.assertRaises(FileExistsError): self.fetch()
        self.assertEqual(self.open.call_count,1)

    def test_incomplete_or_tampered_transfer_not_recovered(self):
        from autopilot.browseract_download import recover_download_evidence
        self.fetch()
        dest=self.root/"voice.mp3"
        dest.unlink()
        with self.assertRaises(FileNotFoundError):
            recover_download_evidence("t1",selected_guid="g1",transfer_dir=self.root,
                                      authorized=True,within_budget=True)
        with self.assertRaises(FileExistsError): self.fetch()
        dest.write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            recover_download_evidence("t1",selected_guid="g1",transfer_dir=self.root,
                                      authorized=True,within_budget=True)

    def test_saved_evidence_wrong_guid_or_denied_scope(self):
        from autopilot.browseract_download import recover_download_evidence
        self.fetch()
        for kw,err in (({"selected_guid":"wrong"},ValueError),({"authorized":False},PermissionError),
                       ({"within_budget":False},TimeoutError)):
            with self.subTest(kw=kw),self.assertRaises(err):
                recover_download_evidence("t1",**{"selected_guid":"g1","transfer_dir":self.root,
                  "authorized":True,"within_budget":True,**kw})
        self.assertEqual(self.open.call_count,1)

    @unittest.skipUnless(__import__("os").name=="posix","POSIX permissions required")
    def test_published_transfer_and_evidence_are_private(self):
        import stat
        self.fetch()
        for name in ("voice.mp3",".browseract-transfer.json"):
            self.assertEqual(stat.S_IMODE((self.root/name).stat().st_mode),0o600)
