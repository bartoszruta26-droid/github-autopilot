"""Optional caller result checks must stay outside measured intervals."""
import unittest
from autopilot.synthetic_microbench import measure_synthetic

SHA = "a" * 40


def ticks(*numbers):
    values = iter(numbers)
    return lambda: next(values)


def measure(operation=lambda: 7, **kw):
    return measure_synthetic(operation, head_sha=SHA, **kw)


class SyntheticResultVerificationTests(unittest.TestCase):
    def test_check_runs_for_each_warmup_and_sample(self):
        checked = []
        result = measure(warmups=2, repeats=2,
                         wall_clock=ticks(0, 5, 5, 15),
                         cpu_clock=ticks(0, 3, 3, 8),
                         verify_result=lambda value: checked.append(value) is None)
        self.assertEqual(checked, [7] * 4)
        self.assertEqual(result["callerResultChecks"], 4)
        self.assertEqual(result["wallSamplesNs"], (5, 10))
        self.assertFalse(result["independentEquivalenceProven"])

    def test_check_occurs_after_both_clock_stops(self):
        actions = []
        def clock(which, values):
            iterator = iter(values)
            def tick():
                actions.append(which)
                return next(iterator)
            return tick
        def operation():
            actions.append("operation")
            return 7
        def check(value):
            actions.append("verify")
            return value == 7
        measure(operation, warmups=0, repeats=1,
                wall_clock=clock("wall", (0, 10)),
                cpu_clock=clock("cpu", (0, 5)),
                verify_result=check)
        self.assertEqual(actions, ["wall", "cpu", "operation", "cpu", "wall", "verify"])

    def test_rejected_operation_output_is_not_success(self):
        with self.assertRaisesRegex(ValueError, "failed caller"):
            measure(lambda: "unexpected", warmups=0, repeats=1,
                    wall_clock=ticks(0, 1), cpu_clock=ticks(0, 1),
                    verify_result=lambda value: value == 7)

    def test_non_boolean_checker_verdict_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "must return a boolean"):
            measure(warmups=0, repeats=1, wall_clock=ticks(0, 1),
                    cpu_clock=ticks(0, 1), verify_result=lambda _: 1)

    def test_noncallable_checker_is_rejected(self):
        for bad in (False, 1, "check"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                measure(verify_result=bad)

    def test_no_checker_means_no_proven_equivalence(self):
        result = measure(warmups=0, repeats=1,
                         wall_clock=ticks(0, 1), cpu_clock=ticks(0, 1))
        self.assertEqual(result["callerResultChecks"], 0)
        self.assertIs(result["independentEquivalenceProven"], False)

    def test_checker_exception_propagates(self):
        def fail(_):
            raise RuntimeError("local validator failed")
        with self.assertRaisesRegex(RuntimeError, "local validator failed"):
            measure(warmups=0, repeats=1,
                    wall_clock=ticks(0, 1), cpu_clock=ticks(0, 1),
                    verify_result=fail)


if __name__ == "__main__":
    unittest.main()
