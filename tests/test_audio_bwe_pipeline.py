import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from autopilot.audio_bwe import validate_extension
from autopilot.audio_bwe_pipeline import expand_for_export
from test_audio_bwe import write_wave


class BWEPipelineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / 'source.wav'
        self.model = self.root / 'trusted.onnx'
        self.model.write_bytes(b'fixture')
        self.spec = {'model': self.model, 'model_sha256': hashlib.sha256(b'fixture').hexdigest(),
                     'device': 'cpu', 'authorized': True}
        write_wave(self.source, [1000,-1000]*160)
        self.calls = []

    def runner(self, args):
        self.calls.append(args)
        dest = Path(args[args.index('--output')+1])
        write_wave(dest, [1000,-1000]*480, 48000)
        result = validate_extension(self.source, dest)
        result.update(modelSha256=self.spec['model_sha256'], provider='CPUExecutionProvider',
                      runtimeVersion='fixture', contract='mono-pcm16-16000-to-48000-v1')
        return subprocess.CompletedProcess(args, 0, json.dumps(result).encode(), b'')

    def test_valid_child_receipt_and_output(self):
        before = self.source.read_bytes()
        out, result = expand_for_export(self.source, self.root, spec=self.spec, run=self.runner)
        self.assertEqual(out, self.root/'bwe-expanded.wav')
        self.assertEqual(result['output']['sampleRate'],48000)
        self.assertFalse(result['qualityVerified'])
        self.assertEqual(result['input']['sha256'],hashlib.sha256(before).hexdigest())
        self.assertEqual(self.source.read_bytes(),before)
        self.assertEqual(len(self.calls),1)

    def test_no_downsampling_or_unauthorized_execution(self):
        with self.assertRaises(PermissionError):
            expand_for_export(self.source,self.root,spec={**self.spec,'authorized':False},run=self.runner)
        write_wave(self.source,[1000,-1000]*160,48000)
        with self.assertRaises(ValueError):
            expand_for_export(self.source,self.root,spec=self.spec,run=self.runner)
        self.assertEqual(self.calls,[])

    def test_forged_receipt_rejected(self):
        def forged(args):
            response = self.runner(args)
            result = json.loads(response.stdout)
            result['qualityVerified'] = True
            return subprocess.CompletedProcess(args,0,json.dumps(result).encode(),b'')
        with self.assertRaises(ValueError):
            expand_for_export(self.source,self.root,spec=self.spec,run=forged)

    def test_child_failure_propagates_no_fallback(self):
        def fail(args):
            raise subprocess.TimeoutExpired(args,1)
        with self.assertRaises(subprocess.TimeoutExpired):
            expand_for_export(self.source,self.root,spec=self.spec,run=fail)
        self.assertFalse((self.root/'bwe-expanded.wav').exists())
