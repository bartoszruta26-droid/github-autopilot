import importlib.util
import math
from pathlib import Path
import struct
import tempfile
import unittest
import wave
from autopilot.audio_bwe_benchmark import compare_waveforms

HAS_NUMPY=importlib.util.find_spec("numpy") is not None


def write(path,rate,frames,tones):
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,rate,0,"NONE","not compressed"))
        w.writeframes(b"".join(struct.pack("<h",int(sum(a*math.sin(2*math.pi*f*i/rate)
                  for f,a in tones))) for i in range(frames)))


@unittest.skipUnless(HAS_NUMPY,"optional NumPy runtime")
class BWEBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.paths=[self.root/(name+".wav") for name in ("source","reference","baseline","candidate")]
        low=[(750,3000)]
        high=[(12000,1500)]
        write(self.paths[0],16000,1600,low)
        write(self.paths[1],48000,4800,low+high)
        write(self.paths[2],48000,4800,low)
        write(self.paths[3],48000,4800,low+high)
    def run_compare(self,**kw):
        return compare_waveforms(*self.paths,**dict(dict(aligned=True,authorized=True),**kw))
    def test_reference_match_zero_error_and_baseline_positive(self):
        r=self.run_compare()
        for v in r["metrics"]["candidate"].values():self.assertEqual(v,0)
        self.assertGreater(r["metrics"]["baseline"]["highBandRelativeError"],0.9)
        self.assertLess(r["deltaCandidateMinusBaseline"]["highBandRelativeError"],0)
        self.assertEqual(r["highBandAboveHz"],8000)
        self.assertFalse(r["perceptualQualityVerified"])
        self.assertFalse(r["trainedModelVerified"])
        self.assertFalse(r["baselineMethodVerified"])
    def test_added_noise_worse_than_baseline(self):
        write(self.paths[3],48000,4800,[(750,3000),(18000,5000)])
        r=self.run_compare()
        self.assertGreater(r["deltaCandidateMinusBaseline"]["highBandRelativeError"],0)
    def test_silent_reference_has_undefined_band_ratios(self):
        for p in self.paths[1:]:write(p,48000,4800,[])
        r=self.run_compare()
        self.assertIsNone(r["referenceHighBandFraction"])
        self.assertIsNone(r["metrics"]["candidate"]["highBandRelativeError"])
        self.assertIsNone(r["metrics"]["candidate"]["fullBandRelativeError"])
        self.assertEqual(r["metrics"]["candidate"]["rmse"],0)
    def test_length_mismatch_refused(self):
        write(self.paths[3],48000,4799,[(750,3000)])
        with self.assertRaises(ValueError):self.run_compare()
    def test_source_full_rate_refused(self):
        write(self.paths[0],48000,4800,[(750,3000)])
        with self.assertRaises(ValueError):self.run_compare()
    def test_short_clip_refused(self):
        write(self.paths[0],16000,100,[(750,3000)])
        for p in self.paths[1:]:write(p,48000,300,[(750,3000)])
        with self.assertRaises(ValueError):self.run_compare()
    def test_explicit_alignment_and_authorization(self):
        with self.assertRaises(PermissionError):self.run_compare(authorized=False)
        with self.assertRaises(ValueError):self.run_compare(aligned=False)
    def test_input_bytes_unchanged(self):
        before=[p.read_bytes() for p in self.paths]
        self.run_compare()
        self.assertEqual([p.read_bytes() for p in self.paths],before)
