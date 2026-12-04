import unittest
from autopilot.onnx_provider_evidence import assess_placement

CPU="CPUExecutionProvider"
GPU="CUDAExecutionProvider"

def event(provider, op="MatMul"):
    return {"cat":"Node","name":"fixture_kernel_time","args":{"provider":provider,"op_name":op}}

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
