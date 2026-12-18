"""II-3 synthetic benchmark stability matrix; never evidence of host speedup."""
import unittest
from autopilot.benchmark import analyze_benchmark

HEAD = "a" * 40


def sample(pair, group, *, seconds=10, units=2, reads=4, termination="COMPLETE"):
    return dict(pair=str(pair), group=group, head=HEAD, model="fixture",
                pluginVersion=None if group == "A" else "0.43.3-6.18",
                seconds=seconds, reads=reads, writes=1, verifiedUnits=units,
                interventions=0, regressions=0, termination=termination,
                host="synthetic", protocol="local-fixture", scope="bench",
                branch=f"test/{pair}/{group}", sessionId=f"s-{pair}-{group}",
                observation="SYNTHETIC", evidenceRef=f"e-{pair}-{group}")


def pairs(count=3):
    return [sample(i, group) for i in range(count) for group in ("A", "B")]


class SyntheticBenchmarkStability(unittest.TestCase):
    def test_many_pairs_are_permutation_invariant(self):
        data = pairs(101)
        expected = analyze_benchmark(data)
        self.assertEqual(expected, analyze_benchmark(data[::-1]))
        self.assertEqual(expected["matchedPairs"], 101)
        self.assertFalse(expected["hostEvidenceReady"])

    def test_nearest_rank_p95_and_even_median(self):
        data = pairs(4)
        for i, seconds in enumerate((4, 8, 2, 6, 10, 5, 3, 7)):
            data[i]["seconds"] = seconds
        stat = analyze_benchmark(data)["metrics"]["seconds"]
        self.assertEqual((stat["medianA"], stat["medianB"]), (3.5, 6.5))
        self.assertEqual((stat["p95A"], stat["p95B"]), (10, 8))

    def test_missing_value_reduces_only_its_metric_coverage(self):
        data = pairs()
        data[1]["reads"] = None
        metrics = analyze_benchmark(data)["metrics"]
        self.assertEqual(metrics["reads"]["pairs"], 2)
        self.assertEqual(metrics["seconds"]["pairs"], 3)

    def test_zero_seconds_excludes_throughput_not_pair(self):
        data = pairs()
        data[1]["seconds"] = 0
        result = analyze_benchmark(data)
        self.assertEqual(result["matchedPairs"], 3)
        self.assertEqual(result["metrics"]["verifiedUnitsPerHour"]["pairs"], 2)

    def test_repeated_receipt_is_not_independent(self):
        data = pairs()
        data[3]["evidenceRef"] = data[0]["evidenceRef"]
        with self.assertRaises(ValueError):
            analyze_benchmark(data)

    def test_same_branch_within_pair_is_excluded(self):
        data = pairs()
        data[1]["branch"] = data[0]["branch"]
        result = analyze_benchmark(data)
        self.assertEqual(result["matchedPairs"], 2)
        self.assertIn({"pair": "0", "reason": "NOT_INDEPENDENT"}, result["excluded"])

    def test_changed_source_commit_excludes_pair(self):
        data = pairs()
        data[1]["head"] = "b" * 40
        result = analyze_benchmark(data)
        self.assertIn({"pair": "0", "reason": "CONTEXT_MISMATCH"}, result["excluded"])

    def test_unknown_termination_is_not_comparable(self):
        data = pairs()
        for row in data[:2]:
            row["termination"] = "UNKNOWN"
        result = analyze_benchmark(data)
        self.assertIn({"pair": "0", "reason": "TERMINATION_UNCOMPARABLE"}, result["excluded"])

    def test_boolean_duration_rejected(self):
        data = pairs()
        data[0]["seconds"] = True
        with self.assertRaises(ValueError):
            analyze_benchmark(data)

    def test_huge_integer_counts_do_not_forge_host_evidence(self):
        data = pairs()
        for row in data:
            row["reads"] = 10 ** 30
        result = analyze_benchmark(data)
        self.assertEqual(result["metrics"]["reads"]["medianA"], 10 ** 30)
        self.assertFalse(result["hostEvidenceReady"])


if __name__ == "__main__":
    unittest.main()
