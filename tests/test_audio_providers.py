"""Piper integration and local imported narration, no network required."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from autopilot.audio_export import export_audio, import_audio

class ProviderTests(unittest.TestCase):
    def test_piper_requires_local_model(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises((ValueError, FileNotFoundError)):
                export_audio("Próba", d, "test", engine="piper")
            self.assertFalse((Path(d)/"test.wav").exists())

    def test_unknown_engine_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                export_audio("Próba", d, "test", engine="unknown")

    @unittest.skipUnless(all(shutil.which(x) for x in ("ffmpeg","ffprobe","espeak")), "audio tools required")
    def test_piper_adapter_and_import(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"original.wav"
            subprocess.run(["espeak","-v","pl","-w",str(source),"Próba"],check=True)
            model=root/"pl-test.onnx"
            model.write_bytes(b"fixture only")
            config=root/"pl-test.onnx.json"
            config.write_text(json.dumps({"language":{"code":"pl_PL"}}))
            # Adapter contract only: a fixture stands in for real Piper output.
            # This does not constitute a real neural inference test.
            with patch("autopilot.audio_export._synthesize_piper",side_effect=lambda text, m, c, wav, **kw: shutil.copyfile(source,wav)) as adapter:
                result=export_audio("Próba",root,"piper",engine="piper",model=model,
                                    formats=["wav"])
                adapter.assert_called_once()
            self.assertEqual(result["provider"],"piper")
            self.assertEqual(result["files"][0]["sampleRate"],96000)
            self.assertEqual(result["files"][0]["bitDepth"],24)
            original=source.read_bytes()
            p=import_audio(source,root,"imported",formats=["wav","flac"])
            self.assertEqual(p["provider"],"imported_audio")
            self.assertEqual(p["source"]["codec"],"pcm_s16le")
            self.assertEqual(p["files"][0]["bitDepth"],24)
            self.assertEqual(source.read_bytes(),original)
            with self.assertRaises(FileExistsError):
                import_audio(source,root,"imported",formats=["wav"])

    def test_import_missing_file(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(FileNotFoundError):
                import_audio(Path(d)/"missing.aac",d,"out")
