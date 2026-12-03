"""MP3 is the default output, not the only supported output."""
import inspect
import hashlib
from pathlib import Path
import tempfile
import unittest
import shutil
import wave
from autopilot.audio_export import DEFAULT_FORMATS, FORMATS, import_audio, export_audio
from autopilot.audio_recovery import verify_imported_export
from autopilot.browser_audio import process_download
from autopilot.browser_work import resume_browser_audio, recover_browser_audio
from autopilot.browseract_executor_work import export_work_download

class DefaultFormatTests(unittest.TestCase):
    def test_all_entry_points_agree_on_default(self):
        self.assertEqual(DEFAULT_FORMATS, ("mp3",))
        self.assertEqual(set(FORMATS), {"wav","mp3","aac","flac"})
        for f in (import_audio, export_audio, verify_imported_export, process_download,
                  resume_browser_audio, recover_browser_audio, export_work_download):
            with self.subTest(entry=f.__name__):
                self.assertEqual(inspect.signature(f).parameters["formats"].default,("mp3",))

    @unittest.skipUnless(all(shutil.which(x) for x in ("ffmpeg","ffprobe")),"audio tools required")
    def test_default_import_and_read_only_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"original.wav"
            with wave.open(str(source),"wb") as w:
                w.setparams((1,2,22050,0,"NONE","not compressed"))
                w.writeframes(b"\0\0"*2205)
            original=source.read_bytes()
            result=import_audio(source,root,"narration")
            self.assertEqual([f["format"] for f in result["files"]],["mp3"])
            self.assertEqual({p.name for p in root.iterdir()},
                             {"original.wav","narration.mp3","narration.json"})
            self.assertEqual(result["files"][0]["sampleRate"],44100)
            self.assertIsNone(result["files"][0]["bitDepth"])
            self.assertEqual(result["files"][0]["bitRate"],320000)
            import json, subprocess
            probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","a:0",
                "-show_entries","stream=bit_rate,sample_rate","-of","json",str(root/"narration.mp3")]))
            self.assertEqual(probe["streams"][0],{"sample_rate":"44100","bit_rate":"320000"})
            self.assertEqual(source.read_bytes(),original)
            if __import__('os').name == 'posix':
                import stat
                for name in ('narration.mp3','narration.json'):
                    self.assertEqual(stat.S_IMODE((root/name).stat().st_mode),0o600)
            self.assertEqual(verify_imported_export(root,"narration",
                source_sha256=hashlib.sha256(original).hexdigest()),result)


    @unittest.skipUnless(all(shutil.which(x) for x in ("ffmpeg","ffprobe")),"audio tools required")
    def test_mp3_does_not_inherit_source_metadata(self):
        import json
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"original.wav"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                "sine=frequency=440:sample_rate=22050:duration=1",
                "-metadata","title=PRIVATE_TITLE","-metadata","artist=PRIVATE_ARTIST",
                "-metadata","comment=PRIVATE_COMMENT","-c:a","pcm_s16le",str(source)],check=True)
            def tags(path):
                return json.loads(subprocess.check_output(["ffprobe","-v","error",
                    "-show_entries","format_tags:stream_tags","-of","json",str(path)]))
            original=source.read_bytes()
            self.assertIn("PRIVATE_TITLE",str(tags(source)))
            import_audio(source,root,"narration")
            self.assertNotIn("PRIVATE_",str(tags(root/"narration.mp3")))
            self.assertEqual(source.read_bytes(),original)
