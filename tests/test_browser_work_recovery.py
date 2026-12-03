"""Recover an already committed audio export without browser or FFmpeg replay."""
import hashlib
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import wave
from autopilot.browser_work import recover_browser_audio, resume_browser_audio
from test_browser_work import pending, receipt, options

class RecoverBrowserWorkTests(unittest.TestCase):
    def test_denied_stale_or_pending_never_reads_manifest(self):
        for obs, expected in ((options(scope_authorized=False),"BLOCKED"),
                              (options(observed_revision=5),"RECONCILE"),
                              (options(within_budget=False),"TIME_END")):
            with patch("autopilot.browser_work.verify_imported_export") as verify:
                result=recover_browser_audio(pending(),receipt(),"missing","lesson",
                                             formats=["wav"],**obs)
                self.assertEqual(result["action"],expected)
                verify.assert_not_called()
        with patch("autopilot.browser_work.verify_imported_export") as verify:
            result=recover_browser_audio(pending(),receipt(responseId="other"),"missing",
                                         "lesson",formats=["wav"],**options())
            self.assertEqual(result["action"],"VERIFY_WORK")
            verify.assert_not_called()

    def test_missing_manifest_never_converts(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"lesson.wav").write_bytes(b"partial batch")
            with patch("autopilot.browser_work.process_download") as convert:
                result=recover_browser_audio(pending(),receipt(),root,"lesson",
                    formats=["wav"],**options())
                self.assertEqual(result["action"],"RECONCILE_OUTPUT")
                convert.assert_not_called()
                self.assertEqual((root/"lesson.wav").read_bytes(),b"partial batch")

    @unittest.skipUnless(all(shutil.which(x) for x in ("ffmpeg","ffprobe")),"audio tools required")
    def test_real_conversion_then_read_only_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); inbox=root/"inbox"; inbox.mkdir()
            src=inbox/"voice.wav"
            with wave.open(str(src),"wb") as w:
                w.setparams((1,2,22050,0,"NONE","not compressed"))
                w.writeframes(b"\0\0"*2205)
            data=src.read_bytes()
            info={"jobId":"lesson-01","state":"complete","file":src.name,
                  "bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
            original=resume_browser_audio(pending(),receipt(download=info),inbox,
                        root/"out","lesson",formats=["wav"],**options())
            wav=root/"out"/"lesson.wav"
            before=wav.stat().st_mtime_ns
            with patch("autopilot.browser_work.process_download") as convert:
                result=recover_browser_audio(pending(),receipt(download=info),root/"out",
                    "lesson",formats=["wav"],**options(host="CHAT",browser_control=False))
                self.assertEqual(result["action"],"CONTINUE_AUTOPILOT")
                self.assertTrue(result["recovered"])
                self.assertEqual(result["manifest"],original["manifest"])
                self.assertEqual(wav.stat().st_mtime_ns,before)
                convert.assert_not_called()
            wav.write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                recover_browser_audio(pending(),receipt(download=info),root/"out",
                    "lesson",formats=["wav"],**options())
