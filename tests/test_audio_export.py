"""Offline narration exports: validation and real-tool smoke when available."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from autopilot.audio_export import export_audio

class AudioExportTests(unittest.TestCase):
    def test_bad_text_and_formats(self):
        with tempfile.TemporaryDirectory() as d:
            for text, formats in (("",["wav"]),("tekst",["exe"]),("tekst",[]),("tekst",["mp3","mp3"])):
                with self.subTest(text=text,formats=formats,engine="espeak"),self.assertRaises(ValueError):
                    export_audio(text,Path(d),"sample",formats=formats,engine="espeak")
    def test_unsafe_stem(self):
        with tempfile.TemporaryDirectory() as d:
            for stem in ("../sample","a/b","-x",".hidden"):
                with self.subTest(stem=stem),self.assertRaises(ValueError):
                    export_audio("tekst",Path(d),stem,engine="espeak")
    def test_existing_file_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"sample.wav"
            path.write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                export_audio("tekst",Path(d),"sample",formats=["wav"],engine="espeak")
            self.assertEqual(path.read_bytes(),b"existing")
    @unittest.skipUnless(all(shutil.which(x) for x in ("espeak","ffmpeg","ffprobe")),"optional audio tools unavailable")
    def test_real_four_formats(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            result=export_audio("Polska narracja testowa.",root,"sample",engine="espeak",
                                formats=["wav","mp3","aac","flac"])
            self.assertEqual(result["provider"],"espeak")
            self.assertEqual({x["format"] for x in result["files"]},{"wav","mp3","aac","flac"})
            for item in result["files"]:
                p=root/item["file"]
                self.assertGreater(item["durationSeconds"],0)
                self.assertEqual(item["bytes"],p.stat().st_size)
                self.assertEqual(item["sha256"],hashlib.sha256(p.read_bytes()).hexdigest())
            self.assertEqual(json.loads((root/"sample.json").read_text()),result)
