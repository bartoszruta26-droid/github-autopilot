import unittest
from autopilot.operation_profiler import OperationProfiler


class OperationProfilerTests(unittest.TestCase):
    def test_return_and_error_are_not_verified_work(self):
        now=[0]
        profiler=OperationProfiler(clock_ns=lambda:now[0])
        now[0]=5000000
        profiler.local_emission()
        for millis in (10,20,30):
            with profiler.measure("local","executor"):
                now[0]+=millis*1000000
        with self.assertRaises(RuntimeError):
            with profiler.measure("local","executor"):
                now[0]+=40000000
                raise RuntimeError("private output")
        out=profiler.summary()
        self.assertEqual(out["firstLocalEmissionMs"],5)
        self.assertEqual(out["elapsedMs"],105)
        self.assertEqual(out["operations"],[{"provider":"local","operation":"executor",
            "count":4,"raised":1,"p50Ms":25,"p95Ms":40,"totalMs":100}])
        self.assertFalse(out["hostEvidenceReady"])
        self.assertNotIn("private output",repr(out))

    def test_summary_reuses_sorted_durations_for_median(self):
        from unittest.mock import patch
        now = [0]
        profiler = OperationProfiler(clock_ns=lambda: now[0])
        for op, durations in (("odd", (9, 0, 3)), ("even", (8, 1, 5, 2))):
            for duration in durations:
                with profiler.measure("local", op):
                    now[0] += duration * 1000000
        with patch("statistics.sorted", wraps=sorted, create=True) as sort_again:
            out = profiler.summary()
        by_op = {row["operation"]: row for row in out["operations"]}
        self.assertEqual((by_op["odd"]["p50Ms"], by_op["odd"]["p95Ms"],
                          by_op["odd"]["totalMs"]), (3, 9, 12))
        self.assertEqual((by_op["even"]["p50Ms"], by_op["even"]["p95Ms"],
                          by_op["even"]["totalMs"]), (3.5, 8, 16))
        sort_again.assert_not_called()

    def test_missing_emission_and_invalid_labels(self):
        profiler=OperationProfiler(clock_ns=lambda:0)
        self.assertIsNone(profiler.summary()["firstLocalEmissionMs"])
        with self.assertRaises(ValueError):
            with profiler.measure("secret\n","executor"):
                pass
        with profiler.measure("local","outer"):
            with self.assertRaises(RuntimeError):
                with profiler.measure("local","inner"):
                    pass

    def test_regression_rejected(self):
        now=[5]
        profiler=OperationProfiler(clock_ns=lambda:now[0])
        now[0]=4
        with self.assertRaises(ValueError):
            profiler.summary()

    def test_bad_end_clock_does_not_mask_executor_failure(self):
        now=[10]
        profiler=OperationProfiler(clock_ns=lambda:now[0])
        failure=RuntimeError("executor failed")
        with self.assertRaises(RuntimeError) as caught:
            with profiler.measure("local","executor"):
                now[0]=9
                raise failure
        self.assertIs(caught.exception,failure)
        now[0]=20
        summary=profiler.summary()
        self.assertEqual(summary["invalidMeasurements"],1)
        self.assertEqual(summary["operations"],[])
        self.assertFalse(summary["activeMeasurement"])
        self.assertFalse(summary["hostEvidenceReady"])

    def test_bad_end_clock_on_return_fails_closed(self):
        now=[10]
        profiler=OperationProfiler(clock_ns=lambda:now[0])
        with self.assertRaises(ValueError):
            with profiler.measure("local","executor"):
                now[0]=9
        now[0]=20
        summary=profiler.summary()
        self.assertEqual(summary["invalidMeasurements"],1)
        self.assertEqual(summary["operations"],[])
        self.assertFalse(summary["activeMeasurement"])
