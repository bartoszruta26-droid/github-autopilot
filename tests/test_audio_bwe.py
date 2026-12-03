import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
import wave

from autopilot.audio_bwe import read_model, read_pcm16, validate_extension


def write_wave(path, samples, rate=16000, channels=1):
    with wave.open(str(path), 'wb') as w:
        w.setparams((channels, 2, rate, 0, 'NONE', 'not compressed'))
        w.writeframes(struct.pack('<' + 'h'*len(samples), *samples))


class BWETests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.model = self.root/'model.onnx'
        self.model.write_bytes(b'fixture model')
        self.digest = hashlib.sha256(self.model.read_bytes()).hexdigest()
        self.source = self.root/'source.wav'
        self.output = self.root/'enhanced.wav'
        self.samples = [1000,-1000]*800
        write_wave(self.source,self.samples)
        write_wave(self.output,[s for s in self.samples for _ in range(3)],48000)

    def test_model_requires_approval_and_exact_digest(self):
        self.assertEqual(read_model(self.model,self.digest,authorized=True),b'fixture model')
        with self.assertRaises(PermissionError): read_model(self.model,self.digest,authorized=False)
        with self.assertRaises(ValueError): read_model(self.model,'a'*64,authorized=True)
        with self.assertRaises(ValueError): read_model(self.model,self.digest.upper(),authorized=True)

    def test_model_rejects_symlink_and_size_limit(self):
        link=self.root/'link.onnx'; link.symlink_to(self.model)
        with self.assertRaises(ValueError): read_model(link,self.digest,authorized=True)
        with self.assertRaises(ValueError): read_model(self.model,self.digest,authorized=True,max_bytes=3)

    def test_source_contract_is_mono_pcm16_16khz(self):
        info,data=read_pcm16(self.source,rate=16000)
        self.assertEqual(info['frames'],1600)
        self.assertEqual(info['sampleRate'],16000)
        self.assertEqual(len(data),3200)
        write_wave(self.source,self.samples,22050)
        with self.assertRaises(ValueError): read_pcm16(self.source,rate=16000)
        write_wave(self.source,self.samples,16000,channels=2)
        with self.assertRaises(ValueError): read_pcm16(self.source,rate=16000)

    def test_valid_extension_does_not_claim_reconstruction_quality(self):
        result=validate_extension(self.source,self.output)
        self.assertEqual(result['input']['sampleRate'],16000)
        self.assertEqual(result['output']['sampleRate'],48000)
        self.assertEqual(result['output']['frames'],4800)
        self.assertFalse(result['qualityVerified'])
        self.assertEqual(result['input']['sha256'],hashlib.sha256(self.source.read_bytes()).hexdigest())

    def test_rejects_wrong_length_clipped_and_silent_result(self):
        for samples in ([1000]*100,[32767]*4800,[0]*4800):
            with self.subTest(length=len(samples),value=samples[0]):
                write_wave(self.output,samples,48000)
                with self.assertRaises(ValueError): validate_extension(self.source,self.output)

    def test_invalid_budget_and_truncated_wav(self):
        with self.assertRaises(ValueError): read_pcm16(self.source,rate=16000,max_seconds=True)
        self.source.write_bytes(self.source.read_bytes()[:-2])
        with self.assertRaises(ValueError): read_pcm16(self.source,rate=16000)
