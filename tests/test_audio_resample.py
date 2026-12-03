"""High-resolution export profiles and real codec verification."""
import shutil
import tempfile
import unittest
from pathlib import Path
from autopilot.audio_export import export_audio, audio_profile

class ResampleTests(unittest.TestCase):
    def test_default_profile(self):
        p=audio_profile("wav")
        self.assertEqual((p["sampleRate"],p["bitDepth"],p["codec"]),(96000,24,"pcm_s24le"))
    def test_pcm_depths(self):
        for bits,codec in ((8,"pcm_u8"),(16,"pcm_s16le"),(24,"pcm_s24le"),(32,"pcm_s32le"),(64,"pcm_f64le")):
            with self.subTest(bits=bits):
                p=audio_profile("wav",bits=bits,rate=320000)
                self.assertEqual((p["bitDepth"],p["sampleRate"],p["codec"]),(bits,320000,codec))
    def test_lossy_limits_explicit(self):
        for fmt,rate in (("mp3",44100),("aac",96000)):
            p=audio_profile(fmt,bits=64,rate=320000)
            self.assertEqual(p["sampleRate"],rate)
            self.assertIsNone(p["bitDepth"])
    def test_mp3_320k_profile_including_low_requested_rate(self):
        for rate in (22050,44100,96000,192000,320000):
            with self.subTest(rate=rate):
                p=audio_profile("mp3",rate=rate)
                self.assertEqual(p,{"codec":"mp3","sampleRate":44100,"bitDepth":None,
                                    "bitRate":320000})
    def test_flac_compatibility(self):
        for bits,expected in ((8,16),(16,16),(24,24),(32,24),(64,24)):
            self.assertEqual(audio_profile("flac",bits=bits)["bitDepth"],expected)
    def test_invalid_profiles(self):
        for kw in (dict(bits=True),dict(bits=12),dict(rate=0),dict(rate=44000),dict(rate=True)):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                audio_profile("wav",**kw)
    @unittest.skipUnless(all(shutil.which(x) for x in ("espeak","ffmpeg","ffprobe")),"optional audio tools unavailable")
    def test_real_default_and_all_wav_profiles(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=export_audio("Próba.",root,"default",engine="espeak")
            self.assertEqual([f["format"] for f in p["files"]],["mp3"])
            self.assertEqual(p["files"][0]["sampleRate"],44100)
            self.assertIsNone(p["files"][0]["bitDepth"])
            self.assertEqual(p["files"][0]["bitRate"],320000)
            self.assertEqual(p["resampler"],"soxr-vhq")
            self.assertEqual(p["requested"],{"bitDepth":24,"sampleRate":96000})
            for f in p["files"]:
                expected=audio_profile(f["format"])
                self.assertEqual(f["sampleRate"],expected["sampleRate"])
                self.assertEqual(f["bitDepth"],expected["bitDepth"])
            for i,(bits,rate) in enumerate((b,r) for b in (8,16,24,32,64) for r in (22050,44100,96000,192000,320000)):
                p=export_audio("Próba.",root,"sample"+str(i),formats=["wav"],bits=bits,rate=rate,engine="espeak")
                self.assertEqual((p["files"][0]["bitDepth"],p["files"][0]["sampleRate"]),(bits,rate))
