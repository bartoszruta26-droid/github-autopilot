import importlib.util
import unittest
from autopilot.audio_bwe_metrics import compare_waveforms

HAS_NUMPY = importlib.util.find_spec('numpy') is not None


@unittest.skipUnless(HAS_NUMPY, 'optional NumPy runtime')
class SpectralTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.np = np
        t = np.arange(48000, dtype=np.float64) / 48000
        self.base = (.2 * np.sin(2*np.pi*1000*t)).astype(np.float32)
        self.high = (.05 * np.sin(2*np.pi*12000*t)).astype(np.float32)

    def test_detects_new_high_band_without_claiming_quality(self):
        report = compare_waveforms(self.base, self.base+self.high, source_rate=16000)
        self.assertGreater(report['audibleHighBand']['extendedFraction'], .05)
        self.assertLess(report['audibleHighBand']['baselineFraction'], 1e-8)
        self.assertLess(report['lowBandRelativeMagnitudeError'], .001)
        self.assertFalse(report['qualityVerified'])

    def test_identity_and_silence(self):
        report = compare_waveforms(self.base,self.base,source_rate=16000)
        self.assertEqual(report['lowBandRelativeMagnitudeError'],0.)
        self.assertEqual(report['audibleHighBand']['fractionDelta'],0.)
        silent = self.np.zeros_like(self.base)
        report = compare_waveforms(silent,silent,source_rate=16000)
        self.assertIsNone(report['audibleHighBand']['fractionDelta'])
        self.assertIsNone(report['lowBandRelativeMagnitudeError'])

    def test_fullband_source_has_no_evaluable_audible_extension(self):
        for rate in (44100,48000):
            report = compare_waveforms(self.base,self.base+self.high,source_rate=rate)
            self.assertIsNone(report['audibleHighBand'])
            self.assertFalse(report['qualityVerified'])

    def test_rejects_mismatch_and_nonfinite_and_nonmono(self):
        for value in (self.base[:-1],self.base.reshape(1,-1),self.base*float('nan'),self.base*10):
            with self.assertRaises(ValueError):
                compare_waveforms(self.base,value,source_rate=16000)
        for rate in (True,0,96000,12345):
            with self.assertRaises(ValueError):
                compare_waveforms(self.base,self.base,source_rate=rate)

    def test_lowband_change_measured_and_short_signal_rejected(self):
        report=compare_waveforms(self.base,self.base*.5,source_rate=16000)
        self.assertAlmostEqual(report['lowBandRelativeMagnitudeError'],.5,places=5)
        with self.assertRaises(ValueError):
            compare_waveforms(self.base[:100],self.base[:100],source_rate=16000)
