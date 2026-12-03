import hashlib
import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import wave
from autopilot.audio_bwe_evaluate import compare_pcm_files

HAS_TOOLS = importlib.util.find_spec('numpy') is not None and shutil.which('ffmpeg') is not None


@unittest.skipUnless(HAS_TOOLS, 'NumPy and FFmpeg required')
class FileEvaluationTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.np = np
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / 'native.wav'
        self.output = self.root / 'extended.wav'
        self.calls = []

    def tone(self, path, rate, count, high=False):
        np = self.np
        t = np.arange(count, dtype=np.float64) / rate
        signal = .2 * np.sin(2*np.pi*1000*t)
        if high:
            signal += .05 * np.sin(2*np.pi*12000*t)
        with wave.open(str(path), 'wb') as w:
            w.setparams((1,2,rate,0,'NONE','not compressed'))
            w.writeframes(np.rint(signal*32768).astype('<i2').tobytes())

    def ffmpeg(self, args, **kw):
        self.calls.append(args)
        return subprocess.run(args, check=True, capture_output=True, timeout=15, **kw)

    def test_real_soxr_comparison_detects_high_band_without_quality_claim(self):
        self.tone(self.source,16000,16000)
        self.tone(self.output,48000,48000,high=True)
        before={p.name:p.read_bytes() for p in self.root.iterdir()}
        report=compare_pcm_files(self.source,self.output,run=self.ffmpeg)
        self.assertEqual(report['source']['sha256'],hashlib.sha256(before['native.wav']).hexdigest())
        self.assertEqual(report['extended']['sha256'],hashlib.sha256(before['extended.wav']).hexdigest())
        self.assertEqual(report['baseline']['method'],'soxr-vhq-f32le-48000-v1')
        self.assertEqual(report['baseline']['precision'],28)
        self.assertGreater(report['spectral']['audibleHighBand']['extendedFraction'],.05)
        self.assertLess(report['spectral']['lowBandRelativeMagnitudeError'],.02)
        self.assertFalse(report['qualityVerified'])
        self.assertEqual(len(self.calls),1)
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})

    def test_fractional_rate_reports_alignment_and_common_frames(self):
        count=22051
        self.tone(self.source,22050,count)
        expected=(count*48000+22049)//22050
        self.tone(self.output,48000,expected)
        report=compare_pcm_files(self.source,self.output,run=self.ffmpeg)
        align=report['alignment']
        self.assertLessEqual(abs(align['baselineFrames']-align['extendedFrames']),1)
        self.assertEqual(align['comparedFrames'],min(align['baselineFrames'],align['extendedFrames']))
        self.assertFalse(align['perceptualAlignmentVerified'])

    def test_invalid_length_or_short_signal_is_rejected_before_decode(self):
        self.tone(self.source,16000,1600)
        self.tone(self.output,48000,4799)
        with self.assertRaises(ValueError):
            compare_pcm_files(self.source,self.output,run=self.ffmpeg)
        self.tone(self.source,16000,40)
        self.tone(self.output,48000,120)
        with self.assertRaises(ValueError):
            compare_pcm_files(self.source,self.output,run=self.ffmpeg)
        self.assertEqual(self.calls,[])

    def test_malformed_baseline_rejected(self):
        self.tone(self.source,16000,1600)
        self.tone(self.output,48000,4800)
        for raw in (b'bad',b'\0'*400,self.np.full(4800,self.np.nan,dtype='<f4').tobytes()):
            with self.subTest(length=len(raw)),self.assertRaises(ValueError):
                compare_pcm_files(self.source,self.output,
                    run=lambda *a,**kw:subprocess.CompletedProcess(a,0,raw,b''))
