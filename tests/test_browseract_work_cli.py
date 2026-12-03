import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from autopilot.browseract_work_cli import execute_request, read_request, main
from test_browser_work import pending, options

URL="https://chatgpt.com/c/conversation-1"
PAGE="url="+URL+"\ntitle=ChatGPT\n*[7]<button />\n  Download audio\nPRIVATE PAGE CONTENT\n"
# The extra private text is outside the chosen control in the actual click fixture.
CLICK_PAGE=PAGE.replace("PRIVATE PAGE CONTENT\n","")

class WorkCliTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.journal=self.root/"journal"; self.journal.mkdir()
        self.inbox=self.root/"inbox"; self.inbox.mkdir()
        self.context={"session":"existing-1","expected_url":URL,"journal_dir":str(self.journal),
                      "inbox":str(self.inbox),"observed_job_id":"lesson-01",
                      "observed_response_id":"response-123","session_matches":True,
                      "guide_verified":True,"exclusive_session":True,**options()}

    def request(self, command, parameters=None, context=None):
        return {"command":command,"packet":pending(),"context":context or self.context,
                "parameters":parameters if parameters is not None else {}}

    def test_prepare_observe_click_record_and_recover_dispatch(self):
        execute_request(self.request("prepare"))
        with patch("autopilot.browseract_executor._run",return_value=CLICK_PAGE) as run:
            hidden=execute_request(self.request("observe"))
            self.assertEqual(set(hidden),{"stateSha256","stateHidden"})
            self.assertTrue(hidden["stateHidden"])
            shown=execute_request(self.request("observe"),show_state=True)
            self.assertEqual(shown["state"],CLICK_PAGE)
            self.assertEqual(shown["stateSha256"],hidden["stateSha256"])
            r=execute_request(self.request("click",{"state_sha256":hidden["stateSha256"],
                "action":"export-audio","index":7,"label":"Download audio"}))
            self.assertEqual(r["action"],"CLICK_COMMAND_RETURNED")
            data=b"fixture audio"
            (self.inbox/"voice.mp3").write_bytes(data)
            local={k:v for k,v in self.context.items() if k not in
                   ("session_matches","guide_verified","exclusive_session")}
            local.update(options(host="CHAT",browser_control=False,export_available=False))
            params={"download_action":"export-audio","download_completed":True,
                    "file_correlated":True,"filename":"voice.mp3",
                    "expected_bytes":len(data),"expected_sha256":hashlib.sha256(data).hexdigest()}
            count=run.call_count
            probe=execute_request(self.request("probe",{k:v for k,v in params.items() if k!="expected_sha256"},local))
            self.assertEqual(probe["sha256"],params["expected_sha256"])
            self.assertFalse(probe["receiptCreated"])
            receipt=execute_request(self.request("record",params,local))
            self.assertEqual(receipt,execute_request(self.request("recover",params,local)))
            self.assertEqual(run.call_count,count)

    def test_missing_authority_or_extra_command_fields_rejected(self):
        for req in (self.request("prepare",context={k:v for k,v in self.context.items()
                                                if k!="scope_authorized"}),
                    self.request("prepare",{"shell":"arbitrary"}),
                    self.request("run")):
            with self.subTest(req=req["command"]),self.assertRaises(ValueError):
                execute_request(req)
        self.assertEqual(list(self.journal.iterdir()),[])

    def test_raw_state_requires_explicit_observe(self):
        execute_request(self.request("prepare"))
        with patch("autopilot.browseract_executor._run",return_value=PAGE):
            self.assertNotIn("PRIVATE PAGE CONTENT",str(execute_request(self.request("observe"))))
            self.assertIn("PRIVATE PAGE CONTENT",execute_request(self.request("observe"),show_state=True)["state"])
        with self.assertRaises(ValueError):
            execute_request(self.request("prepare"),show_state=True)

    def test_request_duplicate_fields_size_and_symlink(self):
        file=self.root/"req.json"
        for raw in ('{"command":"prepare","command":"click"}'," "*65537):
            file.write_text(raw)
            with self.assertRaises(ValueError): read_request(file)
        link=self.root/"link.json"
        link.symlink_to(file)
        with self.assertRaises(ValueError): read_request(link)

    def test_main_sanitizes_invalid_private_request(self):
        file=self.root/"req.json"
        file.write_text(json.dumps({"command":"PRIVATE_SECRET"}))
        out,err=io.StringIO(),io.StringIO()
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):
            status=main(["--request",str(file)])
        self.assertEqual(status,1)
        self.assertEqual(out.getvalue(),"")
        self.assertEqual(json.loads(err.getvalue())["code"],"INVALID_REQUEST_OR_EVIDENCE")
        self.assertNotIn("PRIVATE_SECRET",err.getvalue())


    def test_export_requires_existing_receipt_and_distinct_authorized_output(self):
        execute_request(self.request("prepare"))
        out=self.root/"output"; out.mkdir()
        with patch("autopilot.browseract_executor._run",return_value=CLICK_PAGE) as run:
            snap=execute_request(self.request("observe"))
            execute_request(self.request("click",{"state_sha256":snap["stateSha256"],
                "action":"export-audio","index":7,"label":"Download audio"}))
            data=b"fixture audio"
            (self.inbox/"voice.mp3").write_bytes(data)
            local={k:v for k,v in self.context.items() if k not in
                   ("session_matches","guide_verified","exclusive_session")}
            local.update(options(host="CHAT",browser_control=False,export_available=False))
            p={"download_action":"export-audio","download_completed":True,
               "file_correlated":True,"filename":"voice.mp3",
               "expected_bytes":len(data),"expected_sha256":hashlib.sha256(data).hexdigest(),
               "output_dir":str(out),"stem":"lesson","output_authorized":True}
            count=run.call_count
            for extra in ({"output_authorized":False},{"output_dir":str(self.inbox)},
                          {"output_dir":str(self.root)},{"output_dir":str(self.journal)}):
                with self.subTest(extra=extra),self.assertRaises((ValueError,PermissionError)):
                    execute_request(self.request("export",{**p,**extra},local))
            with self.assertRaises(FileNotFoundError):
                execute_request(self.request("export",p,local))
            self.assertEqual(list(out.iterdir()),[])
            self.assertEqual(run.call_count,count)

    @unittest.skipUnless(__import__("shutil").which("ffmpeg") and __import__("shutil").which("ffprobe"),
                         "FFmpeg required")
    def test_terminal_conversion_and_recovery_with_real_wav(self):
        import wave
        execute_request(self.request("prepare"))
        out=self.root/"output"; out.mkdir()
        with patch("autopilot.browseract_executor._run",return_value=CLICK_PAGE) as run:
            snap=execute_request(self.request("observe"))
            execute_request(self.request("click",{"state_sha256":snap["stateSha256"],
                "action":"export-audio","index":7,"label":"Download audio"}))
            with wave.open(str(self.inbox/"voice.wav"),"wb") as w:
                w.setparams((1,2,22050,0,"NONE","not compressed"))
                w.writeframes(b"\0\0"*2205)
            data=(self.inbox/"voice.wav").read_bytes()
            local={k:v for k,v in self.context.items() if k not in
                   ("session_matches","guide_verified","exclusive_session")}
            local.update(options(host="CHAT",browser_control=False,export_available=False))
            p={"download_action":"export-audio","download_completed":True,
               "file_correlated":True,"filename":"voice.wav","expected_bytes":len(data),
               "expected_sha256":hashlib.sha256(data).hexdigest()}
            execute_request(self.request("record",p,local))
            p.update(output_dir=str(out),stem="lesson",output_authorized=True,formats=["wav","flac"])
            count=run.call_count
            result=execute_request(self.request("export",p,local))
            self.assertEqual(result["action"],"CONTINUE_AUTOPILOT")
            self.assertEqual(len(result["manifest"]["files"]),2)
            with self.assertRaises(FileExistsError):
                execute_request(self.request("export",p,local))
            before={f.name:f.stat().st_mtime_ns for f in out.iterdir()}
            recovered=execute_request(self.request("recover-export",p,local))
            self.assertTrue(recovered["recovered"])
            self.assertEqual(recovered["manifest"],result["manifest"])
            self.assertEqual({f.name:f.stat().st_mtime_ns for f in out.iterdir()},before)
            self.assertEqual(run.call_count,count)
            self.assertEqual((self.inbox/"voice.wav").read_bytes(),data)


    @unittest.skipUnless(__import__("shutil").which("ffmpeg") and __import__("shutil").which("ffprobe"),
                         "FFmpeg required")
    def test_terminal_default_mp3_and_recovery(self):
        import wave
        execute_request(self.request("prepare"))
        out=self.root/"output"; out.mkdir()
        with patch("autopilot.browseract_executor._run",return_value=CLICK_PAGE) as run:
            snap=execute_request(self.request("observe"))
            execute_request(self.request("click",{"state_sha256":snap["stateSha256"],
                "action":"export-audio","index":7,"label":"Download audio"}))
            with wave.open(str(self.inbox/"voice.wav"),"wb") as w:
                w.setparams((1,2,22050,0,"NONE","not compressed"))
                w.writeframes(b"\0\0"*2205)
            data=(self.inbox/"voice.wav").read_bytes()
            local={k:v for k,v in self.context.items() if k not in
                   ("session_matches","guide_verified","exclusive_session")}
            local.update(options(host="CHAT",browser_control=False,export_available=False))
            p={"download_action":"export-audio","download_completed":True,
               "file_correlated":True,"filename":"voice.wav","expected_bytes":len(data),
               "expected_sha256":hashlib.sha256(data).hexdigest()}
            execute_request(self.request("record",p,local))
            p.update(output_dir=str(out),stem="lesson",output_authorized=True,budget_seconds=300)
            count=run.call_count
            result=execute_request(self.request("export",p,local))
            self.assertEqual(result["action"],"CONTINUE_AUTOPILOT")
            self.assertEqual([f["format"] for f in result["manifest"]["files"]],["mp3"])
            self.assertEqual(set(f.name for f in out.iterdir()),{"lesson.mp3","lesson.json"})
            self.assertEqual(result["manifest"]["files"][0]["sampleRate"],44100)
            self.assertIsNone(result["manifest"]["files"][0]["bitDepth"])
            self.assertEqual(execute_request(self.request("recover-export",p,local))["manifest"],
                             result["manifest"])
            self.assertEqual(run.call_count,count)
            self.assertEqual((self.inbox/"voice.wav").read_bytes(),data)


    @unittest.skipUnless(__import__("shutil").which("ffmpeg") and __import__("shutil").which("ffprobe"),
                         "FFmpeg required")
    def test_terminal_bwe_export_and_recovery_require_separate_options(self):
        from autopilot.audio_bwe import validate_extension
        from test_audio_bwe import write_wave
        execute_request(self.request("prepare"))
        out=self.root/"output"; out.mkdir()
        model=self.root/"trusted.onnx"; model.write_bytes(b"fixture")
        spec={"model":str(model),"model_sha256":hashlib.sha256(b"fixture").hexdigest(),
              "device":"cpu","authorized":True}
        with patch("autopilot.browseract_executor._run",return_value=CLICK_PAGE) as browser:
            snap=execute_request(self.request("observe"))
            execute_request(self.request("click",{"state_sha256":snap["stateSha256"],
                "action":"export-audio","index":7,"label":"Download audio"}))
            write_wave(self.inbox/"voice.wav",[1000,-1000]*800)
            data=(self.inbox/"voice.wav").read_bytes()
            local={k:v for k,v in self.context.items() if k not in
                   ("session_matches","guide_verified","exclusive_session")}
            local.update(options(host="CHAT",browser_control=False,export_available=False))
            p={"download_action":"export-audio","download_completed":True,
               "file_correlated":True,"filename":"voice.wav","expected_bytes":len(data),
               "expected_sha256":hashlib.sha256(data).hexdigest()}
            execute_request(self.request("record",p,local))
            p.update(output_dir=str(out),stem="lesson",output_authorized=True)
            count=browser.call_count

            def expand(source,stage,*,spec,run):
                dest=stage/"bwe-expanded.wav"
                write_wave(dest,[1000,-1000]*2400,48000)
                proof=validate_extension(source,dest)
                proof.update(modelSha256=spec["model_sha256"],provider="CPUExecutionProvider",
                             runtimeVersion="fixture",contract="mono-pcm16-16000-to-48000-v1")
                return dest,proof

            with patch("autopilot.audio_export.expand_for_export",side_effect=expand) as inference:
                result=execute_request(self.request("export",{**p,"bwe":spec},local))
                self.assertEqual(result["action"],"CONTINUE_AUTOPILOT")
                self.assertEqual(result["manifest"]["source"]["sha256"],p["expected_sha256"])
                self.assertEqual(result["manifest"]["files"][0]["bitRate"],320000)
                proof=result["manifest"]["bwe"]
                self.assertFalse(proof["qualityVerified"])
                self.assertEqual(inference.call_count,1)
                with self.assertRaises(ValueError):
                    execute_request(self.request("recover-export",p,local))
                with self.assertRaises(ValueError):
                    execute_request(self.request("recover-export",{**p,"bwe":spec},local))
                with self.assertRaises(ValueError):
                    execute_request(self.request("export",{**p,"expected_bwe":proof},local))
                recovered=execute_request(self.request("recover-export",{**p,"expected_bwe":proof},local))
                self.assertEqual(recovered["manifest"],result["manifest"])
                self.assertTrue(recovered["recovered"])
                self.assertEqual(inference.call_count,1)
            self.assertEqual(browser.call_count,count)
            self.assertEqual((self.inbox/"voice.wav").read_bytes(),data)
            self.assertEqual(set(f.name for f in out.iterdir()),{"lesson.mp3","lesson.json"})
