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
