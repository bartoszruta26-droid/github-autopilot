"""Actual FFmpeg round trips and fail-closed private source snapshots."""
import hashlib
import math
import os
from pathlib import Path
import shutil
import struct
import tempfile
import unittest
from unittest.mock import patch
import wave
from autopilot.audio_export import (audio_profile, import_audio, _copy_import_source,
    _deadline, AudioBudgetExpired, MAX_IMPORT_BYTES, PCM, RATES)

TOOLS=all(shutil.which(x) for x in ("ffmpeg","ffprobe"))
class AudioProfileMatrixTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.src=self.root/"source.wav"
        with wave.open(str(self.src),"wb") as w:
            w.setparams((1,2,16000,0,"NONE","not compressed"))
            w.writeframes(b"".join(struct.pack("<h",int(2000*math.sin(2*math.pi*400*i/16000)))
                                   for i in range(1600)))
    def test_exact_private_snapshot(self):
        dest=self.root/"copy.wav"
        _copy_import_source(self.src,dest,deadline=_deadline(10))
        self.assertEqual(dest.read_bytes(),self.src.read_bytes())
        with self.assertRaises(FileExistsError):
            _copy_import_source(self.src,dest,deadline=_deadline(10))
    def test_empty_oversized_and_nonregular(self):
        empty=self.root/"empty.wav";empty.touch()
        large=self.root/"large.wav"
        with large.open("wb") as f:f.truncate(MAX_IMPORT_BYTES+1)
        for src in (empty,large,self.root):
            with self.subTest(src=src),self.assertRaises(ValueError):
                _copy_import_source(src,self.root/"copy.wav",deadline=_deadline(10))
        self.assertFalse((self.root/"copy.wav").exists())
    @unittest.skipUnless(hasattr(os,"mkfifo"),"POSIX fixture required")
    def test_fifo_refused_without_blocking(self):
        src=self.root/"fifo.wav";os.mkfifo(src)
        with self.assertRaises(ValueError):
            _copy_import_source(src,self.root/"copy.wav",deadline=_deadline(1))
    def test_symlink_refused(self):
        p=self.root/"link.wav";p.symlink_to(self.src)
        with self.assertRaises(ValueError):
            _copy_import_source(p,self.root/"copy.wav",deadline=_deadline(10))
    def test_timeout_before_snapshot(self):
        with patch("autopilot.audio_export.time.monotonic",return_value=10):
            with self.assertRaises(AudioBudgetExpired):
                _copy_import_source(self.src,self.root/"copy.wav",deadline=9)
        self.assertFalse((self.root/"copy.wav").exists())
    def test_source_replacement_detected(self):
        dest=self.root/"copy.wav"
        remaining_calls=0
        replacement=self.root/"replacement.wav"
        replacement.write_bytes(self.src.read_bytes())
        def clock(deadline):
            nonlocal remaining_calls
            remaining_calls+=1
            if remaining_calls==3:
                os.replace(replacement,self.src)
            return 10
        with patch("autopilot.audio_export._remaining",side_effect=clock):
            with self.assertRaises(ValueError):
                _copy_import_source(self.src,dest,deadline=10)
    def test_profile_matrix_contract(self):
        for rate in RATES:
            for depth,codec in PCM.items():
                with self.subTest(rate=rate,depth=depth):
                    self.assertEqual(audio_profile("wav",bits=depth,rate=rate),
                                     dict(codec=codec,sampleRate=rate,bitDepth=depth))
                    self.assertEqual(audio_profile("flac",bits=depth,rate=rate)["bitDepth"],
                                     16 if depth<=16 else 24)
                    self.assertEqual(audio_profile("mp3",bits=depth,rate=rate),
                                     dict(codec="mp3",sampleRate=44100,bitDepth=None,bitRate=320000))
                    self.assertEqual(audio_profile("aac",bits=depth,rate=rate)["sampleRate"],min(rate,96000))
    @unittest.skipUnless(TOOLS,"optional FFmpeg tools unavailable")
    def test_real_wav_all_25_profiles(self):
        before=hashlib.sha256(self.src.read_bytes()).hexdigest()
        for rate in RATES:
            for depth,codec in PCM.items():
                with self.subTest(rate=rate,depth=depth):
                    result=import_audio(self.src,self.root/"exports",f"wav-{depth}-{rate}",
                                        formats=["wav"],bits=depth,rate=rate)
                    item=result["files"][0]
                    self.assertEqual((item["codec"],item["sampleRate"],item["bitDepth"]),(codec,rate,depth))
                    self.assertEqual(result["source"]["sha256"],before)
                    self.assertEqual(item["sha256"],hashlib.sha256((self.root/"exports"/item["file"]).read_bytes()).hexdigest())
        self.assertEqual(hashlib.sha256(self.src.read_bytes()).hexdigest(),before)
    @unittest.skipUnless(TOOLS,"optional FFmpeg tools unavailable")
    def test_real_compressed_rate_matrix(self):
        for rate in RATES:
            with self.subTest(rate=rate):
                result=import_audio(self.src,self.root/"exports",f"compressed-{rate}",
                                    formats=["flac","mp3","aac"],bits=24,rate=rate)
                for item in result["files"]:
                    profile=audio_profile(item["format"],bits=24,rate=rate)
                    for key,value in profile.items():
                        self.assertEqual(item[key],value)
