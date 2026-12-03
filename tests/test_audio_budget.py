"""Shared monotonic audio budget, including publication rollback."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from autopilot.audio_export import _deadline, _run, _publish_outputs, AudioBudgetExpired, import_audio

class AudioBudgetTests(unittest.TestCase):
    def test_strict_budget(self):
        for v in (True, 0, 901, 1.5, "10"):
            with self.subTest(v=v), self.assertRaises(ValueError):
                _deadline(v)

    def test_subprocesses_share_remaining_budget(self):
        clock=[100.]
        def invoke(*args, **kw):
            clock[0]+=2
            return subprocess.CompletedProcess(args,0,b"",b"")
        with patch("autopilot.audio_export.time.monotonic",side_effect=lambda:clock[0]), \
             patch("autopilot.audio_export.subprocess.run",side_effect=invoke) as run:
            deadline=_deadline(5)
            _run(["one"],deadline=deadline)
            _run(["two"],deadline=deadline)
            self.assertEqual([x.kwargs["timeout"] for x in run.call_args_list],[5.,3.])
            with self.assertRaises(AudioBudgetExpired):
                _run(["three"],deadline=deadline)
            self.assertEqual(run.call_count,3)
            with self.assertRaises(AudioBudgetExpired):
                _run(["four"],deadline=deadline)
            self.assertEqual(run.call_count,3)

    def test_timeout_sanitized(self):
        with patch("autopilot.audio_export.subprocess.run",side_effect=subprocess.TimeoutExpired("private",1)):
            with self.assertRaisesRegex(AudioBudgetExpired,"Audio subprocess timed out"):
                _run(["private"],deadline=_deadline(5))

    def test_expired_import_does_not_publish(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); source=root/"original.wav"; source.write_bytes(b"fixture")
            out=root/"out"
            with patch("autopilot.audio_export.time.monotonic",side_effect=[100.,102.]):
                with self.assertRaises(AudioBudgetExpired):
                    import_audio(source,out,"lesson",budget_seconds=1)
            self.assertFalse(out.exists())

    def test_expired_publication_rolls_back_own_files(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); stage=root/"stage"; stage.mkdir()
            (stage/"lesson.mp3").write_bytes(b"audio")
            (stage/"lesson.json").write_bytes(b"manifest")
            with patch("autopilot.audio_export.time.monotonic",side_effect=[100.,102.]):
                with self.assertRaises(AudioBudgetExpired):
                    _publish_outputs(stage,root,["lesson.mp3","lesson.json"],deadline=101.)
            self.assertFalse((root/"lesson.mp3").exists())
            self.assertFalse((root/"lesson.json").exists())
