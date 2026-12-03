import hashlib
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from autopilot.audio_bwe_onnx import run_onnx
from test_audio_bwe import write_wave

HAS_NUMPY = importlib.util.find_spec('numpy') is not None
HAS_ONNX = importlib.util.find_spec('onnx') is not None and importlib.util.find_spec('onnxruntime') is not None


@unittest.skipUnless(HAS_NUMPY, 'optional NumPy runtime')
class ONNXTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.np = np
        temp=tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.model=self.root/'model.onnx'; self.model.write_bytes(b'local model fixture')
        self.sha=hashlib.sha256(self.model.read_bytes()).hexdigest()
        self.src=self.root/'source.wav'; write_wave(self.src,[2000,-2000]*160)
        self.out=self.root/'expanded.wav'

    def fake_runtime(self, *, output=None, providers=('CPUExecutionProvider',), wrong_type=False):
        np=self.np
        session=SimpleNamespace(get_providers=lambda:list(providers), disable_fallback=lambda:None,
            get_inputs=lambda:[SimpleNamespace(name='input',type='tensor(float)' if not wrong_type else 'tensor(int64)',shape=[1,1,'T'])],
            get_outputs=lambda:[SimpleNamespace(name='output',type='tensor(float)',shape=[1,1,'T3'])],
            run=lambda names,feed:[np.repeat(feed['input'],3,axis=2) if output is None else output])
        opts=SimpleNamespace(intra_op_num_threads=0,inter_op_num_threads=0,add_session_config_entry=lambda *args:None)
        def create(raw, **kw):
            self.assertEqual(raw,b'local model fixture')
            self.assertEqual(kw['enable_fallback'],False)
            return session
        return SimpleNamespace(__version__='fixture',get_available_providers=lambda:list(providers),
                               SessionOptions=lambda:opts,InferenceSession=create)

    def run_model(self, **kw):
        return run_onnx(self.src,self.out,self.model,self.sha,**{'authorized':True,**kw})

    def test_inference_writes_verified_private_wave_without_altering_source(self):
        before=self.src.read_bytes()
        with patch.dict(sys.modules,{'onnxruntime':self.fake_runtime()}):
            result=self.run_model()
        self.assertEqual(result['modelSha256'],self.sha)
        self.assertEqual(result['provider'],'CPUExecutionProvider')
        self.assertEqual(result['output']['sampleRate'],48000)
        self.assertFalse(result['qualityVerified'])
        self.assertEqual(self.src.read_bytes(),before)
        if os.name=='posix': self.assertEqual(self.out.stat().st_mode & 0o777,0o600)
        with self.assertRaises(FileExistsError): self.run_model()

    def test_bad_shape_nan_clipping_and_wrong_tensor_type_are_rejected(self):
        for runtime in (self.fake_runtime(output=self.np.zeros((1,1,1),dtype=self.np.float32)),
                        self.fake_runtime(output=self.np.full((1,1,960),self.np.nan,dtype=self.np.float32)),
                        self.fake_runtime(output=self.np.ones((1,1,960),dtype=self.np.float32)),
                        self.fake_runtime(wrong_type=True)):
            with self.subTest(runtime=runtime),patch.dict(sys.modules,{'onnxruntime':runtime}),self.assertRaises(ValueError):
                self.run_model()
            self.assertFalse(self.out.exists())

    def test_unavailable_cuda_never_falls_back_to_cpu(self):
        with patch.dict(sys.modules,{'onnxruntime':self.fake_runtime()}),self.assertRaises(RuntimeError):
            self.run_model(device='cuda')
        self.assertFalse(self.out.exists())

    @unittest.skipUnless(HAS_ONNX,'optional ONNX and ONNX Runtime installed')
    def test_real_onnx_runtime_synthetic_model(self):
        import onnx
        from onnx import helper, TensorProto
        # A repetition graph, NOT a trained reconstruction model.
        graph=helper.make_graph([helper.make_node('Tile',['input','repeats'],['output'])], 'fixture',
            [helper.make_tensor_value_info('input',TensorProto.FLOAT,[1,1,'T'])],
            [helper.make_tensor_value_info('output',TensorProto.FLOAT,[1,1,'T3'])],
            initializer=[helper.make_tensor('repeats',TensorProto.INT64,[3],[1,1,3])])
        model=helper.make_model(graph,opset_imports=[helper.make_opsetid('',17)],ir_version=8)
        self.model.write_bytes(model.SerializeToString())
        self.sha=hashlib.sha256(self.model.read_bytes()).hexdigest()
        result=self.run_model()
        self.assertEqual(result['output']['frames'],960)
        self.assertFalse(result['qualityVerified'])
