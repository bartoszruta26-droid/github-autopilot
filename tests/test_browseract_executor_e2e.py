"""Offline local CLI to Work integration with a real subprocess and FFmpeg.

The browser-act executable is a synthetic fixture. No account or real browser
is contacted; actual subprocess dispatch, disk receipts and FFmpeg are tested.
"""
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from autopilot.browseract_executor_work import (
    prepare_work_session, observe_work_state, click_work_control,
    complete_work_download, recover_work_download,
)
from autopilot.browser_work import resume_browser_audio, recover_browser_audio
from test_browser_work import pending, options

SCRIPT = """#!/usr/bin/env python3
import os
from pathlib import Path
import sys
import wave
root = Path(os.environ["AP_FIXTURE_ROOT"])
with (root / "calls.txt").open("a") as log:
    log.write(" ".join(sys.argv[1:]) + "\\n")
args = sys.argv[1:]
if args[:2] != ["--session", "existing-1"]:
    sys.exit(2)
args = args[2:]
played = root / "played"
if args == ["state"]:
    print("url=https://chatgpt.com/c/conversation-1")
    print("title=ChatGPT")
    print("[8]<button />\\n  Download audio" if played.exists() else "[7]<button />\\n  Read aloud")
elif args == ["click", "7"] and not played.exists():
    played.write_text("fixture")
elif args == ["click", "8"] and played.exists():
    with wave.open(str(root / "inbox" / "voice.wav"), "wb") as w:
        w.setparams((1,2,22050,0,"NONE","not compressed"))
        w.writeframes(b"\\0\\0"*4410)
else:
    sys.exit(3)
"""

@unittest.skipUnless(os.name=="posix" and all(shutil.which(x) for x in ("ffmpeg","ffprobe","python3")),
                     "POSIX and audio tools required")
class LocalExecutorEndToEndTests(unittest.TestCase):
    def test_cli_clicks_conversion_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            journal=root/"journal"; inbox=root/"inbox"; out=root/"audio"; bin_dir=root/"bin"
            journal.mkdir(); inbox.mkdir(); bin_dir.mkdir()
            cli=bin_dir/"browser-act"
            cli.write_text(SCRIPT,encoding="utf-8"); cli.chmod(0o700)
            p=pending()
            binding={"session":"existing-1","expected_url":"https://chatgpt.com/c/conversation-1",
                     "journal_dir":journal,"inbox":inbox,"observed_job_id":"lesson-01",
                     "observed_response_id":"response-123"}
            browser={**binding,"session_matches":True,"guide_verified":True,
                     "exclusive_session":True,**options()}
            local=options(host="CHAT",browser_control=False,export_available=False)
            formats=["wav","flac","mp3","aac"]
            with patch.dict(os.environ,{"PATH":str(bin_dir)+os.pathsep+os.environ.get("PATH",""),
                                        "AP_FIXTURE_ROOT":str(root)}):
                prepare_work_session(p,**browser)
                snap=observe_work_state(p,**browser)
                click_work_control(p,snap,action="read-aloud",index=7,label="Read aloud",**browser)
                snap=observe_work_state(p,**browser)
                click_work_control(p,snap,action="export-audio",index=8,label="Download audio",**browser)
                data=(inbox/"voice.wav").read_bytes()
                digest=hashlib.sha256(data).hexdigest()
                download={**binding,**local,"download_action":"export-audio",
                          "download_completed":True,"file_correlated":True,
                          "filename":"voice.wav","expected_bytes":len(data),"expected_sha256":digest}
                receipt=complete_work_download(p,**download)
                manifest=resume_browser_audio(p,receipt,inbox,out,"lesson",formats=formats,**local)
                self.assertEqual(manifest["action"],"CONTINUE_AUTOPILOT")
                self.assertEqual(manifest["manifest"]["source"]["sha256"],digest)
                self.assertEqual(len(manifest["manifest"]["files"]),4)
                for f in manifest["manifest"]["files"]:
                    self.assertEqual(hashlib.sha256((out/f["file"]).read_bytes()).hexdigest(),f["sha256"])
                before={f.name:f.stat().st_mtime_ns for f in out.iterdir()}
                calls=(root/"calls.txt").read_text().splitlines()
                self.assertEqual(calls,["--session existing-1 state","--session existing-1 state",
                    "--session existing-1 click 7","--session existing-1 state",
                    "--session existing-1 state","--session existing-1 click 8"])
                recovered=recover_work_download(p,**download)
                self.assertEqual(receipt,recovered)
                result=recover_browser_audio(p,recovered,out,"lesson",formats=formats,**local)
                self.assertTrue(result["recovered"])
                self.assertEqual(result["manifest"],manifest["manifest"])
                self.assertEqual((root/"calls.txt").read_text().splitlines(),calls)
                self.assertEqual({f.name:f.stat().st_mtime_ns for f in out.iterdir()},before)
                self.assertEqual((inbox/"voice.wav").read_bytes(),data)
