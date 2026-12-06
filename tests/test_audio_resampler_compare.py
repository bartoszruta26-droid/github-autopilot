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


    def test_spectral_contract_checks_high_tones_and_images(self):
        from autopilot.audio_resampler_compare import spectral_contract
        valid={"sampleRate":96000,"amplitudes":{"1000":.3,"6000":.2,"10000":.001,"15000":.001}}
        self.assertTrue(spectral_contract("upsample96",valid)["grossSpectralChecksPassed"])
        for f,v in (("1000",.1),("6000",.05),("10000",.1)):
            evidence={**valid,"amplitudes":{**valid["amplitudes"],f:v}}
            with self.subTest(f=f),self.assertRaises(RuntimeError):
                spectral_contract("upsample96",evidence)

    def test_downsample_alias_is_not_passband(self):
        from autopilot.audio_resampler_compare import spectral_contract
        evidence={"sampleRate":16000,"amplitudes":{"1000":.3,"4000":.002}}
        result=spectral_contract("downsample16",evidence)
        self.assertEqual(result["imageOrAliasFrequencies"],[4000])
        evidence["amplitudes"]["4000"]=.2
        with self.assertRaises(RuntimeError):
            spectral_contract("downsample16",evidence)

    def test_malformed_spectral_evidence_is_rejected(self):
        from autopilot.audio_resampler_compare import spectral_contract
        for amps in ({"1000":.3},{"1000":.3,"4000":float("nan")},{"1000":True,"4000":0}):
            with self.assertRaises(ValueError):
                spectral_contract("downsample16",{"sampleRate":16000,"amplitudes":amps})


    def test_strict_historical_gate_distinguishes_gross_acceptance(self):
        from autopilot.audio_resampler_compare import spectral_contract
        for rate,name in ((192000,"upsample192"),(320000,"upsample320")):
            good={"sampleRate":rate,"amplitudes":{"1000":.3,"18000":.2,
                                                   "26100":.00001,"43100":.00001}}
            self.assertTrue(spectral_contract(name,good,strict=True)["strictSpectralChecksPassed"])
            for key,value in (("18000",.22),("26100",.006),("43100",.006)):
                evidence={**good,"amplitudes":{**good["amplitudes"],key:value}}
                with self.subTest(name=name,key=key):
                    result=spectral_contract(name,evidence)
                    self.assertTrue(result["grossSpectralChecksPassed"])
                    self.assertFalse(result["strictSpectralChecksPassed"])
                    with self.assertRaises(RuntimeError):
                        spectral_contract(name,evidence,strict=True)
            missing={**good,"amplitudes":dict(good["amplitudes"])}
            del missing["amplitudes"]["43100"]
            with self.assertRaises(ValueError):
                spectral_contract(name,missing,strict=True)

    def test_strict_downsample_alias_gate(self):
        from autopilot.audio_resampler_compare import spectral_contract
        evidence={"sampleRate":16000,"amplitudes":{"1000":.3,"4000":.00001}}
        self.assertTrue(spectral_contract("downsample16",evidence,strict=True)
                        ["strictSpectralChecksPassed"])
        evidence["amplitudes"]["4000"]=.006
        self.assertFalse(spectral_contract("downsample16",evidence)["strictSpectralChecksPassed"])
        with self.assertRaises(RuntimeError):
            spectral_contract("downsample16",evidence,strict=True)
        with self.assertRaises(ValueError):
            spectral_contract("downsample16",evidence,strict=1)

    def test_strict_high_rate_spectrum_rejects_malformed_evidence(self):
        from autopilot.audio_resampler_compare import spectral_contract
        good={"sampleRate":192000,"amplitudes":{"1000":.3,"18000":.2,
                                               "26100":.00001,"43100":.00001}}
        for key,value in (("43100",float("nan")),("18000",True)):
            with self.subTest(key=key),self.assertRaises(ValueError):
                spectral_contract("upsample192",
                    {**good,"amplitudes":{**good["amplitudes"],key:value}},strict=True)
        for key,value in (("1000",.1),("18000",0),("26100",.05)):
            with self.subTest(key=key),self.assertRaises(RuntimeError):
                spectral_contract("upsample192",
                    {**good,"amplitudes":{**good["amplitudes"],key:value}},strict=True)
        with self.assertRaises(ValueError):
            spectral_contract("upsample192",{**good,"sampleRate":192000.0},strict=True)

    def test_benchmark_rejects_output_that_only_passes_gross_gate(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from autopilot.audio_resampler_compare import benchmark
        # Independently synthesize a downsampled signal with the correct
        # passband and an alias above the historical strict ceiling .005.
        samples=array("f",(.3*math.sin(2*math.pi*1000*i/16000)
                         +.006*math.sin(2*math.pi*4000*i/16000)
                         for i in range(16000)))
        with patch("autopilot.audio_resampler_compare.subprocess.run",
                   return_value=SimpleNamespace(stdout=encode(samples))):
            with self.assertRaisesRegex(RuntimeError,"Strict synthetic spectral regression"):
                benchmark("fixture-ffmpeg","downsample16",1)
