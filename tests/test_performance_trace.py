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
                        {"evidenceRef":"read-1"},{"phase":"guessed_model"},
                        {"phase":["tool_read"]},{"phase":{"label":"tool_read"}}):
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
        for speed in (0,True,float("inf"),10**400):
            with self.assertRaises(ValueError):
                amdahl_bounds(trace(),"local_compute",speed)

    def test_amdahl_keeps_a_measured_unaccelerated_nanosecond(self):
        from autopilot.performance_trace import amdahl_bounds
        wall = 10**17
        record = trace(wallNs=wall, spans=[
            {"phase":"local_compute","startNs":0,"endNs":wall-1,"evidenceRef":"cpu"},
            {"phase":"tool_read","startNs":wall-1,"endNs":wall,"evidenceRef":"read"},
        ])
        result = amdahl_bounds(record, "local_compute", wall)
        self.assertEqual(result["status"], "HYPOTHETICAL")
        self.assertEqual(result["lower"], wall / 2)
        self.assertEqual(result["upper"], result["lower"])

    def test_amdahl_full_acceleration_returns_max_finite_speedup(self):
        from sys import float_info
        from autopilot.performance_trace import amdahl_bounds
        record = trace(wallNs=2, spans=[
            {"phase":"local_compute","startNs":0,"endNs":1,"evidenceRef":"cpu"},
        ])
        result = amdahl_bounds(record, "local_compute", float_info.max)
        self.assertAlmostEqual(result["lower"], 2.0)
        self.assertEqual(result["upper"], float_info.max)
        record["spans"][0]["endNs"] = 2
        result = amdahl_bounds(record, "local_compute", float_info.max)
        self.assertEqual(result["lower"], result["upper"])
        self.assertEqual(result["upper"], float_info.max)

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
