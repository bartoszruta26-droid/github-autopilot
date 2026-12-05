"""AP-118 profile evidence, distinct from configured provider and hardware proof."""
import importlib.util
import tempfile
from pathlib import Path
import unittest

class ProviderEvidenceTests(unittest.TestCase):
    def event(self,provider="CPUExecutionProvider",dur=2):
        return {"cat":"Node","name":"private_node_kernel_time","ph":"X","ts":10,"dur":dur,
                "args":{"provider":provider,"op_name":"Tile"}}

    def test_exact_provider_placement_without_raw_node_names(self):
        from autopilot.onnx_provider_evidence import summarize_placement
        events=[{"cat":"Session","name":"model_run"},self.event(),self.event()]
        r=summarize_placement(events,expected_provider="CPUExecutionProvider")
        self.assertEqual(r["providerCounts"],{"CPUExecutionProvider":2})
        self.assertEqual(r["nodeEvents"],2)
        self.assertFalse(r["hardwareAccelerationVerified"])
        self.assertNotIn("private_node",str(r))

    def test_missing_placement_and_fallback_cannot_pass(self):
        from autopilot.onnx_provider_evidence import summarize_placement
        for events in ([],[{"cat":"Session","name":"model_run"}],
                       [self.event("CUDAExecutionProvider"),self.event()],
                       [{"cat":"Node","name":"a_kernel_time","dur":3,"args":{}}],
                       [self.event(dur=float("inf"))],[self.event(dur=True)]):
            with self.subTest(events=events),self.assertRaises(ValueError):
                summarize_placement(events,expected_provider="CUDAExecutionProvider")

    @unittest.skipUnless(importlib.util.find_spec("onnx") and importlib.util.find_spec("onnxruntime"),
                         "optional real ONNX runtime")
    def test_real_cpu_trace(self):
        import numpy as np
        import onnxruntime as ort
        from onnx import helper,TensorProto
        from autopilot.onnx_provider_evidence import read_placement
        graph=helper.make_graph([helper.make_node("Add",["x","y"],["z"])],"synthetic",
             [helper.make_tensor_value_info(n,TensorProto.FLOAT,[2]) for n in ("x","y")],
             [helper.make_tensor_value_info("z",TensorProto.FLOAT,[2])])
        model=helper.make_model(graph,opset_imports=[helper.make_opsetid("",17)],ir_version=8)
        with tempfile.TemporaryDirectory() as tmp:
            opts=ort.SessionOptions()
            opts.enable_profiling=True
            opts.profile_file_prefix=str(Path(tmp)/"ort-private")
            opts.intra_op_num_threads=2
            sess=ort.InferenceSession(model.SerializeToString(),sess_options=opts,
                                      providers=["CPUExecutionProvider"])
            sess.disable_fallback()
            out=sess.run(None,{"x":np.array([1,2],dtype=np.float32),
                               "y":np.array([3,4],dtype=np.float32)})
            np.testing.assert_array_equal(out[0],[4,6])
            profile=Path(sess.end_profiling())
            self.assertEqual(profile.parent,Path(tmp))
            r=read_placement(profile,expected_provider="CPUExecutionProvider")
            self.assertGreater(r["nodeEvents"],0)
            self.assertEqual(set(r["providerCounts"]),{"CPUExecutionProvider"})
            self.assertFalse(r["hardwareAccelerationVerified"])


    def test_incomplete_or_invalid_trace_events_do_not_prove_placement(self):
        from autopilot.onnx_provider_evidence import summarize_placement
        for changes in ({"ph":"B"},{"ts":None},{"ts":True},{"ts":-1},
                        {"ts":float("inf")},{"dur":False},
                        {"args":{"provider":"CPUExecutionProvider"}},
                        {"args":{"provider":"CPUExecutionProvider","op_name":" "}}):
            event=dict(self.event(),**changes)
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                summarize_placement([event],expected_provider="CPUExecutionProvider")

    def test_profile_json_numeric_overflow_and_duplicate_keys(self):
        from autopilot.onnx_provider_evidence import read_placement
        import json
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"profile.json"
            event=json.dumps(self.event())
            for extra in ('{"cat":"Session","value":1e999}',
                          '{"cat":"Session","cat":"Node"}',
                          '{"cat":"Session","value":NaN}'):
                p.write_text("["+event+","+extra+"]",encoding="utf-8")
                with self.subTest(extra=extra),self.assertRaises(ValueError):
                    read_placement(p,expected_provider="CPUExecutionProvider")
            p.write_text("["+event+"]",encoding="utf-8")
            self.assertEqual(read_placement(p,expected_provider="CPUExecutionProvider")["nodeEvents"],1)
