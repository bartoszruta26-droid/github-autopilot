import unittest
from autopilot.performance_trace import summarize_trace


def trace(**kw):
    return {"traceId":"t-1","sourceSha":"a"*40,"environment":"test",
            "workload":"fixture","observation":"SYNTHETIC","wallNs":100,
            "evidenceRef":"root-1","spans":[
                {"phase":"tool_read","startNs":10,"endNs":30,"evidenceRef":"read-1"},
                {"phase":"local_compute","startNs":30,"endNs":40,"evidenceRef":"cpu-1"}],**kw}


class PerformanceTraceTests(unittest.TestCase):
    def test_unclassified_time_is_not_inferred_model_time(self):
        r=summarize_trace(trace())
        self.assertEqual(r["phaseNs"]["tool_read"],20)
        self.assertIsNone(r["phaseNs"]["model_observed"])
        self.assertEqual(r["unclassifiedNs"],70)
        self.assertEqual(r["coverage"],0.3)

    def test_invalid_span_and_duplicate_evidence_fail_closed(self):
        for changes in ({"startNs":29},{"endNs":101},{"startNs":True},
                        {"evidenceRef":"read-1"},{"phase":"guessed_model"}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                r=trace()
                r["spans"][1].update(changes)
                summarize_trace(r)

    def test_empty_and_zero_wall_observation(self):
        r=summarize_trace(trace(wallNs=0,spans=[]))
        self.assertIsNone(r["coverage"])
        self.assertTrue(all(v is None for v in r["phaseNs"].values()))

    def test_amdahl_range_is_hypothetical_and_unknown_not_zero(self):
        from autopilot.performance_trace import amdahl_bounds
        r=amdahl_bounds(trace(),"local_compute",10)
        self.assertEqual(r["status"],"HYPOTHETICAL")
        self.assertAlmostEqual(r["lower"],1/0.91)
        self.assertAlmostEqual(r["upper"],1/0.28)
        self.assertIsNone(amdahl_bounds(trace(),"model_observed",10)["lower"])
        for speed in (0,True,float("inf")):
            with self.assertRaises(ValueError):
                amdahl_bounds(trace(),"local_compute",speed)

    def test_amdahl_preserves_one_ns_residual_at_large_wall_time(self):
        from autopilot.performance_trace import amdahl_bounds, MAX_NS
        record = trace(wallNs=MAX_NS, spans=[
            {"phase":"local_compute","startNs":0,"endNs":MAX_NS-1,"evidenceRef":"cpu-1"},
            {"phase":"tool_read","startNs":MAX_NS-1,"endNs":MAX_NS,"evidenceRef":"read-1"}])
        result = amdahl_bounds(record, "local_compute", 1e30)
        expected = MAX_NS / (1 + (MAX_NS-1)/1e30)
        self.assertAlmostEqual(result["lower"]/expected, 1.0, places=12)
        self.assertEqual(result["lower"], result["upper"])

    def test_amdahl_unrepresentable_speedup_rejected(self):
        from autopilot.performance_trace import amdahl_bounds
        with self.assertRaises(ValueError):
            amdahl_bounds(trace(), "local_compute", 10**400)

    def test_trace_comparison_requires_distinct_receipts_and_comparable_context(self):
        from autopilot.performance_trace import compare_traces
        a=trace()
        b=trace(traceId="t-2",sourceSha="b"*40,evidenceRef="root-2",wallNs=80)
        with self.assertRaisesRegex(ValueError,"reused"):
            compare_traces(a,b)
        for span in b["spans"]:
            span["evidenceRef"] += "-b"
        r=compare_traces(a,b)
        self.assertEqual(r["status"],"DESCRIPTIVE")
        self.assertEqual(r["wallSpeedup"],1.25)
        self.assertIsNone(r["phaseDeltaNs"]["model_observed"])
        self.assertEqual(compare_traces(a,{**b,"workload":"other"})["status"],"INCOMPARABLE")
