import unittest
from autopilot.onnx_provider_evidence import assess_placement

CPU="CPUExecutionProvider"
GPU="CUDAExecutionProvider"

def event(provider, op="MatMul"):
    return {"cat":"Node","name":"fixture_kernel_time","ph":"X","ts":1,"dur":2,
            "args":{"provider":provider,"op_name":op}}

class ProviderEvidenceTests(unittest.TestCase):
    def test_cpu_placement(self):
        r=assess_placement(CPU,[CPU],[CPU],[event(CPU)])
        self.assertEqual(r["status"],"EXECUTED_REQUESTED")
        self.assertFalse(r["nonCpuProviderPlacementVerified"])
    def test_unavailable_never_credited(self):
        self.assertEqual(assess_placement(GPU,[CPU],[],[])["status"],"NOT_RUN")
    def test_session_fallback(self):
        self.assertEqual(assess_placement(GPU,[GPU,CPU],[CPU],[event(CPU)])["status"],"SESSION_FALLBACK")
    def test_node_fallback(self):
        r=assess_placement(GPU,[GPU,CPU],[GPU,CPU],[event(GPU),event(CPU,"Relu")])
        self.assertEqual(r["status"],"MIXED_PLACEMENT")
        self.assertFalse(r["nonCpuProviderPlacementVerified"])
    def test_no_profile_or_cpu_only(self):
        for events in ([],[event(CPU)]):
            self.assertFalse(assess_placement(GPU,[GPU,CPU],[GPU,CPU],events)["nonCpuProviderPlacementVerified"])
    def test_profile_only_requested(self):
        self.assertTrue(assess_placement(GPU,[GPU,CPU],[GPU,CPU],[event(GPU)])["nonCpuProviderPlacementVerified"])
    def test_unknown_node_or_unexpected_provider(self):
        for events in ([event(None)],[event("UnexpectedExecutionProvider")],[event(GPU),event(None)]):
            self.assertEqual(assess_placement(GPU,[GPU,CPU],[GPU,CPU],events)["status"],"PLACEMENT_UNKNOWN")
    def test_non_kernel_ignored(self):
        self.assertEqual(assess_placement(GPU,[GPU,CPU],[GPU,CPU],[{"cat":"Session","name":"fixture_kernel_time","args":{"provider":GPU}}])["status"],"PLACEMENT_UNKNOWN")
    def test_duplicate_provider_lists_rejected(self):
        with self.assertRaises(ValueError):
            assess_placement(CPU,[CPU,CPU],[CPU],[])

    def test_incomplete_or_invalid_timing_cannot_credit_provider(self):
        for changed in ({"ph":"B"},{"ts":None},{"dur":float("inf")},{"dur":-1}):
            with self.subTest(changed=changed):
                row=assess_placement(GPU,[GPU,CPU],[GPU,CPU],[{**event(GPU),**changed}])
                self.assertEqual(row["status"],"PLACEMENT_UNKNOWN")
                self.assertFalse(row["nonCpuProviderPlacementVerified"])
        missing=event(GPU)
        del missing["dur"]
        self.assertEqual(assess_placement(GPU,[GPU],[GPU],[missing])["status"],"PLACEMENT_UNKNOWN")

    def test_inconsistent_availability_never_credits_provider(self):
        with self.assertRaises(ValueError):
            assess_placement(GPU,[CPU],[GPU],[event(GPU)])
        row=assess_placement(GPU,[CPU],[CPU],[event(CPU)])
        self.assertEqual(row["status"],"PLACEMENT_UNKNOWN")
        self.assertFalse(row["nonCpuProviderPlacementVerified"])
        self.assertFalse(row["physicalDeviceUtilizationVerified"])

    def test_file_assessment_preserves_strict_decode_and_hash(self):
        import hashlib
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from autopilot.onnx_provider_evidence import read_provider_assessment
        with TemporaryDirectory() as d:
            p=Path(d)/"profile.json"
            raw=json.dumps([event(CPU)]).encode()
            p.write_bytes(raw)
            row=read_provider_assessment(p,requested=CPU,available=[CPU],active=[CPU])
            self.assertEqual(row["profileSha256"],hashlib.sha256(raw).hexdigest())
            self.assertEqual(row["status"],"EXECUTED_REQUESTED")
            p.write_text('[{"cat":"Node","cat":"Session"}]')
            with self.assertRaises(ValueError):
                read_provider_assessment(p,requested=CPU,available=[CPU],active=[CPU])

    def test_pinned_runtime_thread_metadata_duplicates_do_not_credit_execution(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from autopilot.onnx_provider_evidence import read_provider_assessment
        raw=(b'[{"cat":"Node","name":"fixture_kernel_time","ph":"X","ts":1,"dur":2,'
             b'"args":{"provider":"CPUExecutionProvider","op_name":"MatMul",'
             b'"thread_scheduling_stats":{"sub_threads":{"0":{"num_run":0},'
             b'"0":{"num_run":1}}}}}]')
        with TemporaryDirectory() as d:
            p=Path(d)/"profile.json"
            p.write_bytes(raw)
            for runtime_version in (None,"1.23.0"):
                with self.subTest(runtime_version=runtime_version),self.assertRaises(ValueError):
                    read_provider_assessment(p,requested=CPU,available=[CPU],active=[CPU],
                                             runtime_version=runtime_version)
            row=read_provider_assessment(p,requested=CPU,available=[CPU],active=[CPU],
                                         runtime_version="1.22.1")
            self.assertEqual(row["status"],"EXECUTED_REQUESTED")
            self.assertEqual(row["ignoredRuntimeThreadDuplicateKeys"],1)
            self.assertFalse(row["physicalDeviceUtilizationVerified"])
            self.assertNotIn("num_run",repr(row))

    def test_pinned_runtime_inactive_thread_sentinel(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from autopilot.onnx_provider_evidence import read_provider_assessment
        raw=(b'[{"cat":"Node","name":"fixture_kernel_time","ph":"X","ts":1,"dur":2,'
             b'"args":{"provider":"CPUExecutionProvider","op_name":"MatMul",'
             b'"thread_scheduling_stats":{"sub_threads":{'
             b'"thread::id of a non-executing thread":{"num_run":0,"core":-1},'
             b'"thread::id of a non-executing thread":{"num_run":0,"core":-1}}}}}]')
        with TemporaryDirectory() as d:
            p=Path(d)/"profile.json"
            p.write_bytes(raw)
            row=read_provider_assessment(p,requested=CPU,available=[CPU],active=[CPU],
                                         runtime_version="1.22.1")
            self.assertEqual(row["status"],"EXECUTED_REQUESTED")
            self.assertEqual(row["ignoredRuntimeThreadDuplicateKeys"],1)
            self.assertFalse(row["physicalDeviceUtilizationVerified"])
            for changed in (
                raw.replace(b'"num_run":0',b'"num_run":1',1),
                raw.replace(b'"core":-1',b'"core":0',1),
                raw.replace(b'"core":-1',b'"core":true',1),
                raw.replace(b'"num_run":0',b'"num_run":0,"num_run":0',1),
            ):
                p.write_bytes(changed)
                with self.assertRaises(ValueError):
                    read_provider_assessment(p,requested=CPU,available=[CPU],active=[CPU],
                                             runtime_version="1.22.1")

    def test_pinned_runtime_still_rejects_duplicate_evidence_and_unexpected_metadata(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from autopilot.onnx_provider_evidence import read_provider_assessment
        cases=(
            b'[{"cat":"Node","cat":"Session"}]',
            b'[{"args":{"provider":"CPUExecutionProvider","provider":"CUDAExecutionProvider"}}]',
            b'[{"args":{"thread_scheduling_stats":{"sub_threads":{"abc":0,"abc":1}}}}]',
            b'[{"args":{"thread_scheduling_stats":{"sub_threads":{"0":{"x":0,"x":1}}}}}]',
            b'[{"other":{"thread_scheduling_stats":{"sub_threads":{"0":0,"0":1}}}}]',
        )
        with TemporaryDirectory() as d:
            p=Path(d)/"profile.json"
            for raw in cases:
                p.write_bytes(raw)
                with self.subTest(raw=raw),self.assertRaises(ValueError):
                    read_provider_assessment(p,requested=CPU,available=[CPU],active=[CPU],
                                             runtime_version="1.22.1")
