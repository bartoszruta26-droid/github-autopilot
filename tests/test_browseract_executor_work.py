"""Test local executor against actual Work and binding checks."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from autopilot.browseract_executor_work import (
    prepare_work_session, observe_work_state, click_work_control,
)
from test_browser_work import pending, options

URL = "https://chatgpt.com/c/conversation-1"
PAGE = "url=" + URL + "\ntitle=ChatGPT\n*[7]<button />\n  Read aloud\n"

class ExecutorWorkTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.journal=root/"journal"; self.journal.mkdir()
        self.inbox=root/"inbox"; self.inbox.mkdir()
        self.packet=pending()
        self.kw={"session":"existing-1","expected_url":URL,"journal_dir":self.journal,
                 "inbox":self.inbox,"observed_job_id":"lesson-01",
                 "observed_response_id":"response-123","session_matches":True,
                 "guide_verified":True,"exclusive_session":True,**options()}

    def prepare(self, **kw):
        return prepare_work_session(self.packet,**{**self.kw,**kw})

    def test_bound_click_uses_actual_pending_work_and_saved_binding(self):
        self.prepare()
        with patch("autopilot.browseract_executor._run",return_value=PAGE) as run:
            snap=observe_work_state(self.packet,**self.kw)
            result=click_work_control(self.packet,snap,action="read-aloud",
                                       index=7,label="Read aloud",**self.kw)
            self.assertEqual(result["action"],"CLICK_COMMAND_RETURNED")
            self.assertEqual(run.call_args.args[1],["click","7"])
            count=run.call_count
            with self.assertRaises(FileExistsError):
                click_work_control(self.packet,snap,action="read-aloud",
                                   index=7,label="Read aloud",**self.kw)
            self.assertEqual(run.call_count,count)

    def test_access_and_identity_gates_precede_binding(self):
        for kw in ({"scope_authorized":False},{"observed_head":"b"*40},
                   {"observed_revision":5},{"within_budget":False},{"host":"CHAT"},
                   {"platform_confirmation_required":True},{"browser_control":False},
                   {"export_available":False},{"observed_job_id":"other"},
                   {"observed_response_id":"other"},{"guide_verified":False},
                   {"session_matches":False},{"exclusive_session":False}):
            with self.subTest(kw=kw),self.assertRaises((ValueError,PermissionError)):
                self.prepare(**kw)
        self.assertEqual(list(self.journal.iterdir()),[])

    def test_stale_work_never_calls_cli(self):
        self.prepare()
        with patch("autopilot.browseract_executor._run") as run:
            for kw in ({"observed_revision":5},{"observed_head":"b"*40},
                       {"session":"different"},{"platform_confirmation_required":True}):
                with self.subTest(kw=kw),self.assertRaises((ValueError,PermissionError)):
                    observe_work_state(self.packet,**{**self.kw,**kw})
            run.assert_not_called()

    def test_inbox_requires_reconciliation_before_click(self):
        self.prepare()
        (self.inbox/"voice.wav").write_bytes(b"existing")
        with patch("autopilot.browseract_executor._run") as run:
            with self.assertRaises(FileExistsError):
                click_work_control(self.packet,{},action="read-aloud",index=7,
                                   label="Read aloud",**self.kw)
            run.assert_not_called()

    def test_nonselected_browseract_cannot_create_binding(self):
        candidates=[{"name":"Browser","evidence":"current authorized session",
                     **dict.fromkeys(("available","authorized","sessionMatches",
                                      "control","export","fileAccessible"),True)}]
        with self.assertRaises(ValueError):
            self.prepare(browser_candidates=candidates)
        self.assertEqual(list(self.journal.iterdir()),[])
