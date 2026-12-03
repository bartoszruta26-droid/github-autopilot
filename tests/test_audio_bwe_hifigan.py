import hashlib
import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from autopilot.audio_bwe_hifigan import HIFI_CONTRACT, PAD, BLOCK, kaiser_48k, infer_hifigan
from autopilot.audio_bwe_onnx import run_onnx
from test_audio_bwe import write_wave

HAS_NUMPY = importlib.util.find_spec('numpy') is not None
HAS_ONNX = all(importlib.util.find_spec(x) is not None for x in ('numpy','onnx','onnxruntime'))

@unittest.skipUnless(HAS_NUMPY,'optional numpy')
class HiFiTests(unittest.TestCase):
    def test_native_rates_and_exact_duration(self):
        import numpy as np
        for rate in (8000,16000,22050,24000,44100,48000):
            x=np.sin(np.arange(rate//10,dtype=np.float32)*0.1)*np.float32(.1)
            y=kaiser_48k(x,rate)
            self.assertEqual(len(y),(len(x)*48000+rate-1)//rate)
            self.assertEqual(y.dtype,np.float32)
            self.assertTrue(np.isfinite(y).all())

    def test_context_blocks_match_full_identity_graph(self):
        import numpy as np
        calls=[]
        session=SimpleNamespace(
            get_inputs=lambda:[SimpleNamespace(name='audio',shape=['batch',1,'samples'],type='tensor(float)')],
            get_outputs=lambda:[SimpleNamespace(name='wavenet_out',shape=['batch',1,'samples'],type='tensor(float)')])
        def run(names,feed):
            data=feed['audio']; calls.append(data.shape[-1])
            return [data]
        session.run=run
        x=np.linspace(-.2,.2,2*BLOCK+123,dtype=np.float32)
        y=infer_hifigan(session,x,48000)
        np.testing.assert_array_equal(y[0,0],np.tanh(x))
        self.assertEqual(calls,[BLOCK+2*PAD,BLOCK+2*PAD,123+2*PAD])

    @unittest.skipUnless(HAS_ONNX,'actual ONNX runtime required')
    def test_actual_identity_onnx_dynamic_graph_with_native_22050_input(self):
        from onnx import helper, TensorProto
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); source=root/'source.wav'; dest=root/'expanded.wav'
            write_wave(source,[1000,-1000]*1103,22050)
            model=root/'fixture.onnx'
            graph=helper.make_graph([helper.make_node('Identity',['audio'],['wavenet_out'])],
                'fixture',[helper.make_tensor_value_info('audio',TensorProto.FLOAT,['batch',1,'samples'])],
                [helper.make_tensor_value_info('wavenet_out',TensorProto.FLOAT,['batch',1,'samples'])])
            model.write_bytes(helper.make_model(graph,opset_imports=[helper.make_opsetid('',17)],ir_version=8).SerializeToString())
            result=run_onnx(source,dest,model,hashlib.sha256(model.read_bytes()).hexdigest(),
                            authorized=True,engine='hifiganbwe')
            self.assertEqual(result['contract'],HIFI_CONTRACT)
            self.assertEqual(result['input']['sampleRate'],22050)
            self.assertEqual(result['output']['frames'],(2206*48000+22049)//22050)
            self.assertFalse(result['qualityVerified'])

    def test_frontend_rejects_nonfinite_and_oversized_input(self):
        import numpy as np
        for x, rate in ((np.array([np.nan],dtype=np.float32),48000),
                        (np.array([np.inf],dtype=np.float32),16000),
                        (np.zeros(8000*120+1,dtype=np.float32),8000),
                        (np.zeros(10,dtype=np.float32),48000.0)):
            with self.subTest(rate=rate, size=x.size), self.assertRaises(ValueError):
                kaiser_48k(x,rate)
