"""Offline end-to-end BrowserAct to Work audio path with real FFmpeg.

HTTP is simulated at the transport boundary; no real service or account is
contacted. File transfer, receipts, hashes, conversion and recovery are real.
"""
import hashlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import wave
from autopilot.browseract_work import (bind_download, fetch_bound_transfer,
    complete_bound_transfer, recover_bound_transfer)
from autopilot.browser_work import resume_browser_audio, recover_browser_audio
from test_browser_work import pending, options

class Response(io.BytesIO):
    status=200
    headers={}

@unittest.skipUnless(all(shutil.which(x) for x in ("ffmpeg","ffprobe")),"audio tools required")
class BrowserActEndToEndTests(unittest.TestCase):
    def test_full_transfer_conversion_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            transfer=root/"transfer"; inbox=root/"inbox"; out=root/"audio"
            transfer.mkdir(); inbox.mkdir()
            buf=io.BytesIO()
            with wave.open(buf,"wb") as w:
                w.setparams((1,2,22050,0,"NONE","not compressed"))
                w.writeframes(b"\0\0"*4410)
            audio=buf.getvalue()
            digest=hashlib.sha256(audio).hexdigest()
            p=pending()
            binding=bind_download(p,remote_task_id="task1",selected_guid="g1",
                observed_job_id="lesson-01",observed_response_id="response-123",**options())
            metadata={"task_id":"task1","status":"finished","download_files":[
                {"guid":"g1","file_name":"voice.wav","file_size":len(audio),
                 "status":"completed","progress":100,"expires_at":9999999999999,
                 "download_url":"https://storage.example.invalid/voice?signature=secret"}]}
            api=MagicMock()
            api.open.return_value=Response(json.dumps(metadata).encode())
            storage=MagicMock()
            storage.open.return_value=Response(audio)
            with patch("urllib.request.build_opener",side_effect=[api,storage]) as opener:
                result=fetch_bound_transfer(p,binding,api_key="test-key",transfer_dir=transfer,
                    approved_hosts=["storage.example.invalid"],**options())
                self.assertEqual(result["action"],"TRANSFER_DOWNLOADED")
                self.assertEqual(result["sha256"],digest)
                self.assertNotIn("signature",str(result))
                self.assertEqual(opener.call_count,2)
                self.assertIsNone(storage.open.call_args.args[0].get_header("Authorization"))
                receipt=complete_bound_transfer(p,binding,result,transfer_dir=transfer,
                    inbox=inbox,**options())
                self.assertEqual(receipt["download"]["sha256"],digest)
                manifest=resume_browser_audio(p,receipt,inbox,out,"lesson",
                    formats=["wav","flac","mp3","aac"],**options(host="CHAT",browser_control=False))
                self.assertEqual(manifest["action"],"CONTINUE_AUTOPILOT")
                self.assertEqual(manifest["manifest"]["source"]["sha256"],digest)
                self.assertEqual(len(manifest["manifest"]["files"]),4)
                for f in manifest["manifest"]["files"]:
                    self.assertEqual(hashlib.sha256((out/f["file"]).read_bytes()).hexdigest(),f["sha256"])
                before={f.name:f.stat().st_mtime_ns for f in out.iterdir()}
                local=recover_bound_transfer(p,binding,result,inbox=inbox,**options())
                self.assertEqual(local["receipt"],receipt)
                recovered=recover_browser_audio(p,local["receipt"],out,"lesson",
                    formats=["wav","flac","mp3","aac"],**options(host="CHAT",browser_control=False))
                self.assertTrue(recovered["recovered"])
                self.assertEqual(recovered["manifest"],manifest["manifest"])
                self.assertEqual({f.name:f.stat().st_mtime_ns for f in out.iterdir()},before)
                self.assertEqual(opener.call_count,2)
                self.assertEqual((transfer/"voice.wav").read_bytes(),audio)
                self.assertEqual((inbox/"voice.wav").read_bytes(),audio)
