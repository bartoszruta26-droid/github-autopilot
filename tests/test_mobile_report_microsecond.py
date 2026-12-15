"""Very short measured times must remain distinct from zero or unknown."""
from datetime import datetime, timedelta, timezone
import unittest

from autopilot.run_reporting import mobile_summary, summarize_runs
from test_run_reporting import run


class MobileMicrosecondTests(unittest.TestCase):
    def test_microsecond_rendering_uses_decimal_not_exponent(self):
        start = datetime(2026, 12, 3, 18, tzinfo=timezone.utc)
        for micros, display in ((0, "0"), (1, "0.000001"), (9, "0.000009")):
            with self.subTest(micros=micros):
                stop = start + timedelta(microseconds=micros)
                rows = [run(startedAt=start.isoformat(), endedAt=stop.isoformat())]
                summary = summarize_runs(rows, authorized=True, observation="SYNTHETIC")
                compact = mobile_summary(rows, authorized=True, observation="SYNTHETIC")
                self.assertEqual(summary["summedRunSeconds"]["total"], micros / 1_000_000)
                self.assertEqual(compact[1], f"Measured duration: {display} s (sum of runs)")
                if micros == 0:
                    self.assertIsNone(summary["unitsPerRunHour"])
                self.assertIsNone(summary["hostSpeedup"])

    def test_one_missing_observation_keeps_total_unknown(self):
        rows = [run(endedAt="2026-12-03T18:00:00.000001Z"),
                run("uncounted-clock", endedAt=None)]
        result = summarize_runs(rows, authorized=True, observation="SYNTHETIC")
        self.assertEqual(result["summedRunSeconds"],
                         {"total": None, "observedRuns": 1, "totalRuns": 2})
        self.assertEqual(mobile_summary(rows, authorized=True, observation="SYNTHETIC")[1],
                         "Measured duration: unknown")
