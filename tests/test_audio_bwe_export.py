"""BWE -> SoXR VHQ -> MP3, with original identity and explicit recovery."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from autopilot.audio_export import import_audio, _run
from autopilot.audio_bwe import validate_extension
from autopilot.audio_recovery import verify_imported_export
from test_audio_bwe import write_wave

HAS_TOOLS = all(shutil.which(x) for x in ('ffmpeg','ffprobe'))
HAS_ONNX = all(importlib.util.find_spec(x) is not None for x in ('numpy','onnx','onnxruntime'))

@unittest.skipUnless(HAS_TOOLS,'audio tools required')
class BWEExportTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.source=self.root/'original.wav'
        self.model=self.root/'model.onnx'
        self.model.write_bytes(b'fixture')
        self.spec={'model':self.model,'model_sha256':hashlib.sha256(b'fixture').hexdigest(),
                   'device':'cpu','authorized':True}
        write_wave(self.source,[1000,-1000]*800)
        self.calls=[]

    def fake_child(self,args,*,deadline,**kw):
        self.calls.append(args)
        if args[:3] == [sys.executable,'-m','autopilot.audio_bwe_onnx']:
            src=Path(args[args.index('--source')+1])
            dst=Path(args[args.index('--output')+1])
            write_wave(dst,[1000,-1000]*2400,48000)
            evidence=validate_extension(src,dst)
            evidence.update(modelSha256=self.spec['model_sha256'],provider='CPUExecutionProvider',
                            runtimeVersion='fixture',contract='mono-pcm16-16000-to-48000-v1')
            return subprocess.CompletedProcess(args,0,json.dumps(evidence).encode(),b'')
        return _run(args,deadline=deadline,**kw)

    def test_explicit_bwe_then_soxr_lame_and_readonly_recovery(self):
        before=self.source.read_bytes()
        with patch('autopilot.audio_export._run',side_effect=self.fake_child):
            manifest=import_audio(self.source,self.root,'narration',bwe=self.spec)
        self.assertEqual(self.source.read_bytes(),before)
        self.assertEqual(manifest['source']['sha256'],hashlib.sha256(before).hexdigest())
        self.assertEqual(manifest['source']['sampleRate'],16000)
        self.assertEqual(manifest['bwe']['output']['sampleRate'],48000)
        self.assertFalse(manifest['bwe']['qualityVerified'])
        self.assertEqual(manifest['files'][0]['bitRate'],320000)
        self.assertEqual(manifest['files'][0]['sampleRate'],44100)
        enc=[args for args in self.calls if 'libmp3lame' in args]
        self.assertEqual(len(enc),1)
        self.assertTrue(enc[0][enc[0].index('-i')+1].endswith('/bwe/bwe-expanded.wav'))
        self.assertIn('aresample=44100:resampler=soxr:precision=28',enc[0])
        with self.assertRaises(ValueError):
            verify_imported_export(self.root,'narration',source_sha256=manifest['source']['sha256'])
        self.assertEqual(verify_imported_export(self.root,'narration',
                         source_sha256=manifest['source']['sha256'],expected_bwe=manifest['bwe']),manifest)
        with self.assertRaises(ValueError):
            verify_imported_export(self.root,'narration',source_sha256=manifest['source']['sha256'],
                                   expected_bwe={**manifest['bwe'],'modelSha256':'a'*64})
        self.assertEqual({p.name for p in self.root.iterdir()},
                         {'original.wav','model.onnx','narration.mp3','narration.json'})

    def test_bad_source_or_failed_child_never_publishes(self):
        write_wave(self.source,[1000,-1000]*800,48000)
        with self.assertRaises(ValueError):
            import_audio(self.source,self.root,'narration',bwe=self.spec)
        write_wave(self.source,[1000,-1000]*800)
        def fail(args,*,deadline,**kw):
            if args[:3]==[sys.executable,'-m','autopilot.audio_bwe_onnx']:
                raise RuntimeError('fixture failure')
            return _run(args,deadline=deadline,**kw)
        with patch('autopilot.audio_export._run',side_effect=fail),self.assertRaises(RuntimeError):
            import_audio(self.source,self.root,'narration',bwe=self.spec)
        self.assertFalse((self.root/'narration.mp3').exists())
        self.assertFalse((self.root/'narration.json').exists())

    @unittest.skipUnless(HAS_ONNX,'actual ONNX runtime required')
    def test_actual_synthetic_onnx_then_real_mp3(self):
        from onnx import helper, TensorProto
        graph=helper.make_graph([helper.make_node('Tile',['input','repeats'],['output'])],'fixture',
            [helper.make_tensor_value_info('input',TensorProto.FLOAT,[1,1,'T'])],
            [helper.make_tensor_value_info('output',TensorProto.FLOAT,[1,1,'T3'])],
            initializer=[helper.make_tensor('repeats',TensorProto.INT64,[3],[1,1,3])])
        model=helper.make_model(graph,opset_imports=[helper.make_opsetid('',17)],ir_version=8)
        self.model.write_bytes(model.SerializeToString())
        self.spec['model_sha256']=hashlib.sha256(self.model.read_bytes()).hexdigest()
        result=import_audio(self.source,self.root,'actual',bwe=self.spec)
        self.assertEqual(result['bwe']['provider'],'CPUExecutionProvider')
        self.assertEqual(result['bwe']['output']['frames'],4800)
        self.assertEqual(result['files'][0]['bitRate'],320000)
        self.assertEqual(result['files'][0]['sampleRate'],44100)
        self.assertFalse(result['bwe']['qualityVerified'])


    def test_hifigan_compressed_native_rate_and_original_identity(self):
        from autopilot.audio_bwe import read_pcm16
        import math
        # A Nyquist-frequency alternating fixture is almost removed by MP3.
        # Use a speech-band tone for this transport test, not a reconstruction claim.
        write_wave(self.source,[round(4000*math.sin(2*math.pi*440*i/16000))
                                for i in range(1600)])
        compressed=self.root/"original.mp3"
        subprocess.run(["ffmpeg","-v","error","-i",str(self.source),
                        "-c:a","libmp3lame","-b:a","64k",str(compressed)],check=True)
        before=compressed.read_bytes()
        spec={**self.spec,"engine":"hifiganbwe"}
        def fake_child(args,*,deadline,**kw):
            self.calls.append(args)
            if args[:3]==[sys.executable,"-m","autopilot.audio_bwe_onnx"]:
                src=Path(args[args.index("--source")+1])
                dst=Path(args[args.index("--output")+1])
                info,_=read_pcm16(src,rate=16000)
                write_wave(dst,[round(4000*math.sin(2*math.pi*440*i/48000))
                                for i in range(info["frames"]*3)],48000)
                result=validate_extension(src,dst,source_rate=None)
                result.update(modelSha256=spec["model_sha256"],provider="CPUExecutionProvider",
                              runtimeVersion="fixture",contract="hifiganbwe-wavenet-48000-v1")
                return subprocess.CompletedProcess(args,0,json.dumps(result).encode(),b"")
            return _run(args,deadline=deadline,**kw)
        with patch("autopilot.audio_export._run",side_effect=fake_child):
            manifest=import_audio(compressed,self.root,"hifi",bwe=spec)
        self.assertEqual(compressed.read_bytes(),before)
        self.assertEqual(manifest["source"]["sha256"],hashlib.sha256(before).hexdigest())
        prepared=manifest["bwe"]["sourcePreparation"]
        self.assertEqual(prepared["sampleRate"],16000)
        self.assertEqual(prepared["originalSha256"],manifest["source"]["sha256"])
        self.assertEqual(prepared["decodedSha256"],manifest["bwe"]["input"]["sha256"])
        self.assertNotEqual(prepared["decodedSha256"],prepared["originalSha256"])
        self.assertEqual(manifest["files"][0]["bitRate"],320000)
        self.assertEqual(verify_imported_export(self.root,"hifi",
                         source_sha256=manifest["source"]["sha256"],expected_bwe=manifest["bwe"]),manifest)
        with self.assertRaises(ValueError):
            verify_imported_export(self.root,"hifi",source_sha256=manifest["source"]["sha256"])

    def test_hifigan_rejects_stereo_before_inference(self):
        stereo=self.root/"stereo.wav"
        write_wave(stereo,[1000,-1000]*800,16000,channels=2)
        with patch("autopilot.audio_export.expand_for_export") as infer:
            with self.assertRaises(ValueError):
                import_audio(stereo,self.root,"stereo-output",bwe={**self.spec,"engine":"hifiganbwe"})
            infer.assert_not_called()
        self.assertFalse((self.root/"stereo-output.mp3").exists())
