"""Receive a correlated local download without repeating BrowserAct operations."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from autopilot.browseract_executor import ExecutorError
from autopilot.browseract_executor_work import (
    prepare_work_session, observe_work_state, click_work_control,
    complete_work_download, recover_work_download,
)
from autopilot.browser_work import browser_work_decision
from test_browser_work import pending, options

URL = "https://chatgpt.com/c/conversation-1"
PAGE = "url=" + URL + "\ntitle=ChatGPT\n*[7]<button />\n  Download audio\n"

class ExecutorDownloadTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.journal=root/"journal"; self.journal.mkdir()
        self.inbox=root/"inbox"; self.inbox.mkdir()
        self.packet=pending()
        self.binding={"session":"existing-1","expected_url":URL,"journal_dir":self.journal,
                      "inbox":self.inbox,"observed_job_id":"lesson-01",
                      "observed_response_id":"response-123"}
        self.browser={**self.binding,"session_matches":True,
                      "guide_verified":True,"exclusive_session":True,**options()}
        prepare_work_session(self.packet,**self.browser)
        self.data=b"independently observed local audio"
        self.download={**self.binding,**options(host="CHAT",browser_control=False,
                    export_available=False),"download_action":"export-audio",
                    "download_completed":True,"file_correlated":True,
                    "filename":"voice.mp3","expected_bytes":len(self.data),
                    "expected_sha256":hashlib.sha256(self.data).hexdigest()}

    def click(self, uncertain=False):
        with patch("autopilot.browseract_executor._run",return_value=PAGE) as run:
            snap=observe_work_state(self.packet,**self.browser)
            if uncertain:
                run.side_effect=[PAGE,ExecutorError("uncertain")]
                with self.assertRaises(ExecutorError):
                    click_work_control(self.packet,snap,action="export-audio",index=7,
                                       label="Download audio",**self.browser)
            else:
                click_work_control(self.packet,snap,action="export-audio",index=7,
                                   label="Download audio",**self.browser)
        (self.inbox/"voice.mp3").write_bytes(self.data)

    def complete(self, **kw):
        return complete_work_download(self.packet,**{**self.download,**kw})

    def test_receipt_allows_resume_without_browser_and_readonly_recovery(self):
        self.click()
        with patch("autopilot.browseract_executor._run") as run:
            receipt=self.complete()
            self.assertEqual(receipt["download"]["sha256"],self.download["expected_sha256"])
            self.assertEqual(browser_work_decision(self.packet,receipt=receipt,
                **options(host="CHAT",browser_control=False,export_available=False))["action"],
                "EXPORT_AUDIO")
            self.assertEqual(recover_work_download(self.packet,**self.download),receipt)
            with self.assertRaises(FileExistsError): self.complete()
            run.assert_not_called()

    def test_uncertain_click_requires_independent_completion(self):
        self.click(uncertain=True)
        with self.assertRaises(ValueError): self.complete(download_completed=False)
        self.assertEqual(self.complete()["evidence"][-1],"RECONCILE_CLICK")

    def test_no_journal_no_receipt_even_if_file_exists(self):
        (self.inbox/"voice.mp3").write_bytes(self.data)
        with self.assertRaises(ValueError): self.complete()
        self.assertFalse((self.inbox/"lesson-01.ready.json").exists())

    def test_stale_or_mismatched_download_never_creates_receipt(self):
        self.click()
        for kw in ({"scope_authorized":False},{"observed_revision":5},
                   {"platform_confirmation_required":True},{"file_correlated":False},
                   {"observed_response_id":"other"},{"expected_bytes":1},
                   {"expected_sha256":"a"*64},{"expected_bytes":True}):
            with self.subTest(kw=kw),self.assertRaises((ValueError,PermissionError)):
                self.complete(**kw)
        self.assertFalse((self.inbox/"lesson-01.ready.json").exists())

    def test_tampering_blocks_recovery(self):
        self.click()
        self.complete()
        (self.inbox/"voice.mp3").write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            recover_work_download(self.packet,**self.download)


    def probe(self, **kw):
        from autopilot.browseract_executor_work import probe_work_download
        params = {k:v for k,v in self.download.items() if k != "expected_sha256"}
        return probe_work_download(self.packet, **{**params, **kw})

    def test_probe_computes_digest_without_receipt_or_browser_replay(self):
        self.click()
        with patch("autopilot.browseract_executor._run") as run:
            result = self.probe()
            self.assertEqual(result["action"], "LOCAL_DOWNLOAD_PROBED")
            self.assertEqual(result["sha256"], self.download["expected_sha256"])
            self.assertEqual(result["bytes"], len(self.data))
            self.assertFalse(result["receiptCreated"])
            self.assertFalse((self.inbox/"lesson-01.ready.json").exists())
            receipt = self.complete(expected_sha256=result["sha256"])
            self.assertEqual(receipt["download"]["sha256"], result["sha256"])
            run.assert_not_called()

    def test_probe_needs_independent_completion_and_exact_size(self):
        self.click()
        for kw in ({"download_completed":False}, {"file_correlated":False},
                   {"expected_bytes":1}, {"observed_revision":5},
                   {"observed_response_id":"other"}, {"scope_authorized":False}):
            with self.subTest(kw=kw), self.assertRaises((ValueError, PermissionError)):
                self.probe(**kw)
        self.assertFalse((self.inbox/"lesson-01.ready.json").exists())

    def test_probe_rejects_partial_and_changed_source_before_record(self):
        self.click()
        partial = self.inbox/"voice.mp3.crdownload"
        partial.write_bytes(b"partial")
        with self.assertRaises(ValueError): self.probe()
        partial.unlink()
        observed = self.probe()
        (self.inbox/"voice.mp3").write_bytes(b"x"*len(self.data))
        with self.assertRaises(ValueError):
            self.complete(expected_sha256=observed["sha256"])
        self.assertFalse((self.inbox/"lesson-01.ready.json").exists())
