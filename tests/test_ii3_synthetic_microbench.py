"""Deterministic tests for bounded local synthetic timing, not host benchmarks."""
import unittest
from autopilot.synthetic_microbench import measure_synthetic

SHA = "a" * 40


def ticks(*numbers):
    values = iter(numbers)
    return lambda: next(values)


def measure(operation=lambda: None, **kwargs):
    return measure_synthetic(operation, head_sha=SHA, **kwargs)


class SyntheticMicrobenchTests(unittest.TestCase):
    def test_warmups_are_excluded_from_samples(self):
        calls = []
        result = measure(lambda: calls.append(1), warmups=2, repeats=2,
                         wall_clock=ticks(100, 110, 110, 130),
                         cpu_clock=ticks(200, 205, 205, 210))
        self.assertEqual(len(calls), 4)
        self.assertEqual(result["wallSamplesNs"], (10, 20))
        self.assertEqual(result["cpuSamplesNs"], (5, 5))
        self.assertEqual(result["medianWallNs"], 15)
        self.assertEqual(result["medianCpuNs"], 5)

    def test_zero_duration_is_not_missing(self):
        result = measure(repeats=1, warmups=0, wall_clock=ticks(0, 0),
                         cpu_clock=ticks(0, 0))
        self.assertEqual(result["medianWallNs"], 0)
        self.assertEqual(result["medianCpuNs"], 0)
        self.assertEqual(result["minWallNs"], 0)

    def test_nonmonotonic_wall_clock_rejected(self):
        with self.assertRaisesRegex(ValueError, "regressed"):
            measure(repeats=1, warmups=0, wall_clock=ticks(20, 10),
                    cpu_clock=ticks(0, 5))

    def test_nonmonotonic_cpu_clock_rejected(self):
        with self.assertRaisesRegex(ValueError, "regressed"):
            measure(repeats=1, warmups=0, wall_clock=ticks(0, 10),
                    cpu_clock=ticks(10, 9))

    def test_noninteger_clocks_rejected(self):
        for wall in (ticks(True, 10), ticks(1.5, 10), ticks(-1, 10)):
            with self.subTest(wall=wall), self.assertRaises(ValueError):
                measure(repeats=1, warmups=0, wall_clock=wall,
                        cpu_clock=ticks(1, 5))

    def test_unsupported_counts_rejected(self):
        for kwargs in ({"warmups": True}, {"warmups": -1},
                       {"warmups": 65}, {"repeats": 0},
                       {"repeats": 257}, {"repeats": 1.5}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                measure(**kwargs)

    def test_source_sha_required(self):
        for head in ("short", "Z" * 40, "", None):
            with self.subTest(head=head), self.assertRaises(ValueError):
                measure_synthetic(lambda: None, head_sha=head)

    def test_noncallable_input_rejected(self):
        for operation in (None, "operation", 12):
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                measure(operation)

    def test_callback_failure_is_not_reclassified_as_success(self):
        def fail():
            raise RuntimeError("fixture failed")
        with self.assertRaisesRegex(RuntimeError, "fixture failed"):
            measure(fail, warmups=0, repeats=1,
                    wall_clock=ticks(0), cpu_clock=ticks(0))

    def test_synthetic_never_claims_host_effect_or_quota_savings(self):
        result = measure(repeats=1, warmups=0, wall_clock=ticks(1, 3),
                         cpu_clock=ticks(1, 2))
        self.assertEqual(result["observation"], "SYNTHETIC")
        self.assertEqual(result["sourceHead"], SHA)
        self.assertIsNone(result["hostSpeedup"])
        self.assertIsNone(result["quotaSavings"])


if __name__ == "__main__":
    unittest.main()
