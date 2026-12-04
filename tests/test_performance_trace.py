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
