import math
import unittest
from array import array
from autopilot.audio_resampler_compare import analyze, fixture, encode

class ResamplerEvidenceTests(unittest.TestCase):
    def test_exact_tone_amplitude_and_length(self):
        samples=array("f",(.5*math.sin(2*math.pi*1000*i/16000) for i in range(16000)))
        r=analyze(encode(samples),16000,1,(1000,4000))
        self.assertAlmostEqual(r["amplitudes"]["1000"],.5,places=5)
        self.assertLess(r["amplitudes"]["4000"],1e-6)
        self.assertEqual(r["frames"],16000)
    def test_wrong_length_nonfinite_clipping(self):
        for samples in (array("f",[0])*15999,array("f",[float("nan")])*16000,array("f",[1])*16000):
            with self.assertRaises(ValueError):
                analyze(encode(samples),16000,1,(1000,))
    def test_fixture_is_deterministic(self):
        a,b=fixture("upsample96"),fixture("upsample96")
        self.assertEqual(a,b)
        self.assertEqual(len(a[0]),16000*4)
        with self.assertRaises(ValueError): fixture("unknown")
    def test_invalid_frequency_and_contract(self):
        raw=encode(array("f",[0])*16000)
        for rate,seconds,freq in ((16000,True,(1000,)),(16000,1,(8000,)),(16000,1,(-1,)),(0,1,(1000,))):
            with self.assertRaises(ValueError): analyze(raw,rate,seconds,freq)

    def test_analysis_frequency_budget_and_duplicates(self):
        raw=encode(array("f",[0])*16000)
        for freqs in ((1000,1000),range(1,34),tuple(range(1,34)),None):
            with self.subTest(freqs=freqs),self.assertRaises(ValueError):
                analyze(raw,16000,1,freqs)

    def test_benchmark_rejects_bad_sample_budget_before_running_ffmpeg(self):
        from unittest.mock import patch
        from autopilot.audio_resampler_compare import benchmark
        with patch("autopilot.audio_resampler_compare.subprocess.run") as run:
            for repeats in (False,0,32,1.5):
                with self.assertRaises(ValueError):
                    benchmark("unused","upsample96",repeats)
            run.assert_not_called()


    def test_spectral_gate_covers_every_passband_and_image_frequency(self):
        from autopilot.audio_resampler_compare import validate_spectrum
        good={"amplitudes":{"1000":.3,"18000":.2,"26100":.00001,"43100":.00001}}
        gate=validate_spectrum("upsample192",good)
        self.assertTrue(gate["verified"])
        for key,value in (("1000",.1),("18000",.0),("26100",.05),("43100",float("nan")),("18000",True)):
            with self.subTest(key=key),self.assertRaises(ValueError):
                validate_spectrum("upsample192",{"amplitudes":dict(good["amplitudes"],**{key:value})})
        missing=dict(good["amplitudes"])
        del missing["43100"]
        with self.assertRaises(ValueError): validate_spectrum("upsample192",{"amplitudes":missing})

    def test_downsampling_alias_must_be_suppressed(self):
        from autopilot.audio_resampler_compare import validate_spectrum
        self.assertTrue(validate_spectrum("downsample16",{"amplitudes":{"1000":.3,"4000":.00001}})["verified"])
        with self.assertRaises(ValueError):
            validate_spectrum("downsample16",{"amplitudes":{"1000":.3,"4000":.2}})
