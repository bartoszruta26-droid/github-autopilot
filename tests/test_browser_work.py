"""Work handles browser interaction; AutoPilot resumes only the matching download."""
import hashlib
from pathlib import Path
import shutil
import tempfile
import unittest
import wave
from autopilot.browser_work import browser_work_decision, resume_browser_audio

SHA="a"*40
def packet(**kw):
    return {"taskId":"T1","operationKey":"audio:T1","revision":4,"head":SHA,
            "scope":"authorized response narration","phase":"AUTOPILOT","escalations":0,
            "jobId":"lesson-01","responseId":"response-123",**kw}
def pending(**kw):
    return packet(phase="WORK_PENDING",escalations=1,**kw)
def receipt(**kw):
    return {"taskId":"T1","operationKey":"audio:T1","revision":4,"head":SHA,
            "verified":True,"evidence":["browser download complete"],
            "jobId":"lesson-01","responseId":"response-123",
            "download":{"jobId":"lesson-01","state":"complete","file":"voice.wav",
                        "bytes":128,"sha256":"b"*64},**kw}
def options(**kw):
    return {"observed_head":SHA,"observed_revision":4,"scope_authorized":True,
            "host":"WORK","browser_control":True,"export_available":True,
            "platform_confirmation_required":False,"within_budget":True,**kw}
class BrowserWorkTests(unittest.TestCase):
    def plan(self, p=None, **kw):
        return browser_work_decision(p or packet(),**options(**kw))
    def test_existing_work_clicks_once(self):
        result=self.plan()
        self.assertEqual(result["action"],"USE_EXISTING_WORK")
        self.assertEqual(result["nextEscalations"],1)
        self.assertEqual(result["jobId"],"lesson-01")
    def test_chat_read_only_not_click(self):
        self.assertEqual(self.plan(host="CHAT")["action"],"HANDOFF_READY")
        self.assertEqual(self.plan(browser_control=False)["action"],"HANDOFF_READY")
    def test_no_export_no_click(self):
        self.assertEqual(self.plan(export_available=False)["action"],"HANDOFF_READY")
    def test_platform_confirmation(self):
        self.assertEqual(self.plan(platform_confirmation_required=True)["action"],"AWAIT_PLATFORM_CONFIRMATION")
    def test_pending_no_duplicate(self):
        self.assertEqual(self.plan(pending())["action"],"VERIFY_WORK")
    def test_return_without_browser_control(self):
        self.assertEqual(self.plan(pending(),host="CHAT",browser_control=False,
            receipt=receipt())["action"],"EXPORT_AUDIO")
    def test_wrong_job_response_or_revision(self):
        for changes in ({"jobId":"other"},{"responseId":"other"},{"revision":3}):
            self.assertEqual(self.plan(pending(),receipt=receipt(**changes))["action"],"VERIFY_WORK")
    def test_invalid_download_not_exported(self):
        self.assertEqual(self.plan(pending(),receipt=receipt(download={"state":"complete"}))["action"],"VERIFY_WORK")
    def test_expired_or_unauthorized(self):
        self.assertEqual(self.plan(within_budget=False)["action"],"TIME_END")
        self.assertEqual(self.plan(scope_authorized=False)["action"],"BLOCKED")
    def test_stale_head(self):
        self.assertEqual(self.plan(observed_head="c"*40)["action"],"RECONCILE")
    def test_invalid_identifiers(self):
        for p in (packet(jobId="../x"),packet(responseId="")):
            with self.assertRaises(ValueError):
                self.plan(p)
    @unittest.skipUnless(all(shutil.which(x) for x in ("ffmpeg","ffprobe")),"audio tools required")
    def test_real_resume_conversion(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); inbox=root/"inbox"; inbox.mkdir()
            src=inbox/"voice.wav"
            with wave.open(str(src),"wb") as w:
                w.setparams((1,2,22050,0,"NONE","not compressed"))
                w.writeframes(b"\0\0"*2205)
            data=src.read_bytes()
            info={"jobId":"lesson-01","state":"complete","file":src.name,
                  "bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
            result=resume_browser_audio(pending(),receipt(download=info),inbox,
                       root/"out","lesson",formats=["wav","flac"],**options(host="CHAT"))
            self.assertEqual(result["action"],"CONTINUE_AUTOPILOT")
            self.assertEqual(result["manifest"]["source"]["sha256"],info["sha256"])
            self.assertTrue(all(f["sampleRate"]==96000 and f["bitDepth"]==24
                                for f in result["manifest"]["files"]))
            self.assertEqual(src.read_bytes(),data)
            with self.assertRaises(FileExistsError):
                resume_browser_audio(pending(),receipt(download=info),inbox,
                       root/"out","lesson",formats=["wav","flac"],**options())
