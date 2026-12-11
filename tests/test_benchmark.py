"""Paired performance analysis must never manufacture host evidence."""
import unittest
from autopilot.benchmark import analyze_benchmark

SHA="a"*40
def sample(pair, group, **kw):
    return {"pair":str(pair),"group":group,"head":SHA,"model":"model-1",
            "pluginVersion":"0.39.5" if group=="B" else None,
            "seconds":60,"reads":10,"writes":2,"verifiedUnits":2 if group=="A" else 4,
            "interventions":2,"regressions":0,"termination":"COMPLETE",
            "host":"ANDROID","protocol":"same-task-budget","scope":"scope-1",
            "branch":f"test/{pair}/{group}","sessionId":f"session-{pair}-{group}",
            "observation":"SYNTHETIC","evidenceRef":f"proof:{pair}:{group}",**kw}

def rows():
    return [sample(i,g) for i in range(3) for g in ("A","B")]

class BenchmarkTests(unittest.TestCase):
    def test_synthetic_pairs_are_descriptive_not_host_proof(self):
        r=analyze_benchmark(rows())
        self.assertEqual(r["matchedPairs"],3)
        self.assertFalse(r["hostEvidenceReady"])
        self.assertEqual(r["metrics"]["verifiedUnits"]["medianA"],2)
        self.assertEqual(r["metrics"]["verifiedUnits"]["medianB"],4)
        self.assertEqual(r["metrics"]["verifiedUnits"]["medianDelta"],2)
    def test_three_host_pairs_can_be_ready_with_complete_observations(self):
        r=analyze_benchmark([{**x,"observation":"HOST"} for x in rows()])
        self.assertTrue(r["hostEvidenceReady"])
        self.assertEqual(r["metrics"]["interventionsPerUnit"]["medianB"],0.5)
    def test_fewer_than_three_pairs_cannot_pass_host_gate(self):
        r=analyze_benchmark([{**x,"observation":"HOST"} for x in rows()[:4]])
        self.assertFalse(r["hostEvidenceReady"])
    def test_comparability_mismatch_excluded(self):
        for field,value in (("head","b"*40),("model","other"),("scope","other"),
                           ("host","WEB"),("protocol","other"),("branch","test/0/A")):
            with self.subTest(field=field):
                data=rows()
                data[1][field]=value
                self.assertEqual(analyze_benchmark(data)["matchedPairs"],2)
    def test_duplicate_group_or_session_rejected(self):
        data=rows()
        for bad in (data+[data[0]], [data[0],{**data[1],"sessionId":data[0]["sessionId"]}]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                analyze_benchmark(bad)
    def test_missing_metric_never_becomes_zero(self):
        data=[{**x,"observation":"HOST"} for x in rows()]
        data[1]["reads"]=None
        r=analyze_benchmark(data)
        self.assertEqual(r["metrics"]["reads"]["pairs"],2)
        self.assertFalse(r["hostEvidenceReady"])
    def test_legacy_rows_without_comparability_cannot_pass(self):
        data=rows()
        for x in data:
            for field in ("host","protocol","scope","branch","sessionId","observation","evidenceRef"):
                del x[field]
        self.assertEqual(analyze_benchmark(data)["matchedPairs"],0)
    def test_nonfinite_and_boolean_metrics_rejected(self):
        for field,value in (("seconds",float("nan")),("seconds",float("inf")),
                            ("reads",True),("verifiedUnits",-1)):
            with self.subTest(field=field),self.assertRaises(ValueError):
                analyze_benchmark([{**rows()[0],field:value}])
    def test_unrepresentable_duration_rejected_as_invalid_input(self):
        with self.assertRaises(ValueError):
            analyze_benchmark([{**rows()[0], "seconds": 10**400}])

    def test_nonfinite_derived_throughput_rejected(self):
        data = rows()
        data[1]["seconds"] = 1e-310
        with self.assertRaisesRegex(ValueError, "benchmark"):
            analyze_benchmark(data)

    def test_nonfinite_derived_median_rejected(self):
        data = rows()[:4]
        for row in data:
            row["seconds"] = 1e308
        with self.assertRaisesRegex(ValueError, "benchmark"):
            analyze_benchmark(data)

    def test_zero_units_not_used_as_rate_denominator(self):
        data=rows()
        data[1]["verifiedUnits"]=0
        self.assertEqual(analyze_benchmark(data)["metrics"]["interventionsPerUnit"]["pairs"],2)
    def test_unknown_termination_excluded(self):
        data=rows()
        data[1]["termination"]="UNKNOWN"
        self.assertEqual(analyze_benchmark(data)["matchedPairs"],2)
    def test_mixed_versions_and_observation_kinds_not_host_ready(self):
        data=[{**x,"observation":"HOST"} for x in rows()]
        data[1]["pluginVersion"]="0.39.4"
        self.assertFalse(analyze_benchmark(data)["hostEvidenceReady"])
        data[1]["pluginVersion"]="0.39.5"
        data[1]["observation"]="SYNTHETIC"
        self.assertFalse(analyze_benchmark(data)["hostEvidenceReady"])
    def test_version_must_match_ab_group(self):
        with self.assertRaises(ValueError):
            analyze_benchmark([sample(0,"A",pluginVersion="0.39.5")])
        with self.assertRaises(ValueError):
            analyze_benchmark([sample(0,"B",pluginVersion=None)])
    def test_input_order_independent(self):
        self.assertEqual(analyze_benchmark(rows()),analyze_benchmark(list(reversed(rows()))))

    def test_evidence_cannot_be_reused_across_distinct_pairs(self):
        data=rows()
        data[3]["evidenceRef"]=data[0]["evidenceRef"]
        with self.assertRaisesRegex(ValueError,"Duplicate benchmark evidence"):
            analyze_benchmark(data)

    def test_different_termination_excludes_pair(self):
        data=rows()
        data[1]["termination"]="HOST_LIMIT"
        self.assertEqual(analyze_benchmark(data)["excluded"],
                         [{"pair":"0","reason":"TERMINATION_MISMATCH"}])

    def test_blocked_pairs_and_zero_duration_are_not_host_ready(self):
        data=[{**x,"observation":"HOST","termination":"BLOCKED"} for x in rows()]
        self.assertFalse(analyze_benchmark(data)["hostEvidenceReady"])
        data=[{**x,"observation":"HOST"} for x in rows()]
        data[0]["seconds"]=0
        self.assertFalse(analyze_benchmark(data)["hostEvidenceReady"])

    def test_summary_reuses_sorted_samples_for_median_and_p95(self):
        from unittest.mock import patch
        data = rows() + [sample(3, g) for g in ("A", "B")]
        for pair, (a, b) in enumerate(((4, 8), (1, 2), (10, 5), (3, 7))):
            data[2 * pair]["seconds"] = a
            data[2 * pair + 1]["seconds"] = b
        with patch("statistics.sorted", wraps=sorted, create=True) as sort:
            result = analyze_benchmark(data)["metrics"]["seconds"]
        self.assertEqual(result, dict(pairs=4, p95A=10, p95B=8,
                         medianA=3.5, medianB=6.0, medianDelta=2.5))
        # Only the paired deltas need a separate sort per metric.
        self.assertEqual(sort.call_count, 8)

    def test_throughput_and_nearest_rank_p95_use_observed_values(self):
        data=rows()
        data[1]["seconds"]=120
        result=analyze_benchmark(data)["metrics"]
        self.assertEqual(result["seconds"]["p95B"],120)
        self.assertEqual(result["verifiedUnitsPerHour"]["medianA"],120)
        self.assertEqual(result["verifiedUnitsPerHour"]["medianB"],240)
        data[1]["seconds"]=0
        self.assertEqual(analyze_benchmark(data)["metrics"]["verifiedUnitsPerHour"]["pairs"],2)
