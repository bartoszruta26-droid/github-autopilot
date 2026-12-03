"""Technical acceptance of a local graph; never use private or trained fixtures."""
import hashlib
import importlib.util
import math
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from autopilot.audio_bwe_acceptance import accept_hifigan
from autopilot.audio_bwe_hifigan import HIFI_CONTRACT
from test_audio_bwe import write_wave

HAS_TOOLS = all(shutil.which(x) for x in ('ffmpeg','ffprobe'))
HAS_ONNX = all(importlib.util.find_spec(x) is not None
               for x in ('numpy','onnx','onnxruntime'))


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.source=self.root/'source.wav'
        self.model=self.root/'model.onnx'
        self.model.write_bytes(b'fixture')
        self.sha=hashlib.sha256(self.model.read_bytes()).hexdigest()
        write_wave(self.source,[round(4000*math.sin(2*math.pi*440*i/22050))
                                for i in range(22050)],22050)

    def test_requires_explicit_authorization_before_inference(self):
        with patch('autopilot.audio_bwe_acceptance.expand_for_export') as infer:
            with self.assertRaises(PermissionError):
                accept_hifigan(self.source,self.model,self.sha,authorized=False)
            infer.assert_not_called()

    def test_mismatched_comparison_rejected_before_encoding(self):
        proof={'contract':HIFI_CONTRACT,'modelSha256':self.sha,'qualityVerified':False,
               'technicalChecksPassed':True,'input':{'sha256':'a'*64},
               'output':{'sha256':'b'*64}}
        diag={'source':{'sha256':'c'*64},'extended':proof['output'],'qualityVerified':False}
        with patch('autopilot.audio_bwe_acceptance.expand_for_export',
                   return_value=(self.root/'expanded.wav',proof)), \
             patch('autopilot.audio_bwe_acceptance.compare_pcm_files',return_value=diag), \
             patch('autopilot.audio_bwe_acceptance._import_audio') as encode:
            with self.assertRaises(ValueError):
                accept_hifigan(self.source,self.model,self.sha,authorized=True)
            encode.assert_not_called()

    @unittest.skipUnless(HAS_TOOLS and HAS_ONNX,'actual ONNX runtime and FFmpeg required')
    def test_actual_synthetic_hifi_graph_with_soxr_and_mp3(self):
        from onnx import helper, TensorProto
        graph=helper.make_graph([helper.make_node('Identity',['audio'],['wavenet_out'])],
            'fixture',[helper.make_tensor_value_info('audio',TensorProto.FLOAT,['batch',1,'samples'])],
            [helper.make_tensor_value_info('wavenet_out',TensorProto.FLOAT,['batch',1,'samples'])])
        self.model.write_bytes(helper.make_model(graph,opset_imports=[helper.make_opsetid('',17)],
                                                 ir_version=8).SerializeToString())
        self.sha=hashlib.sha256(self.model.read_bytes()).hexdigest()
        before={p.name:p.read_bytes() for p in self.root.iterdir()}
        report=accept_hifigan(self.source,self.model,self.sha,authorized=True)
        self.assertEqual(report['status'],'TECHNICAL_CHECKS_PASSED')
        self.assertEqual(report['bwe']['modelSha256'],self.sha)
        self.assertEqual(report['bwe']['input']['sampleRate'],22050)
        self.assertEqual(report['bwe']['output']['sampleRate'],48000)
        self.assertEqual(report['diagnostics']['extended'],report['bwe']['output'])
        self.assertEqual(report['diagnostics']['source'],report['bwe']['input'])
        self.assertEqual(report['temporaryEncoding']['source']['sha256'],
                         report['bwe']['output']['sha256'])
        row=report['temporaryEncoding']['files'][0]
        self.assertEqual((row['format'],row['sampleRate'],row['bitRate']),('mp3',44100,320000))
        self.assertFalse(report['qualityVerified'])
        self.assertFalse(report['trainedModelIdentityVerified'])
        self.assertFalse(report['artifactRetained'])
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})
