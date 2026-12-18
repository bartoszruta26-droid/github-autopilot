"""A saved work budget is not evidence that a run interval was measured."""
from copy import deepcopy
from itertools import permutations
import unittest

from autopilot.run_reporting import mobile_summary, summarize_runs
import test_reporting_budget_offset as fixtures


def synthetic(name, start, end):
    row = fixtures.fixture()
    row.update(runId="run-"+name, evidenceRef="proof-"+name,
               terminationRef="stop-"+name, startedAt=start, endedAt=end, verifiedIds=[name])
    for key in ("baseline", "checkpoint"):
        row[key]["sessionId"] = "session-"+name
        row[key]["tasks"][0]["id"] = name
    return row


class ReportingMissingClockTests(unittest.TestCase):
    def test_partial_run_clocks_cannot_be_filled_from_a_saved_budget(self):
        observed = synthetic("measured", "2026-12-03T18:10:00Z", "2026-12-03T18:10:00Z")
        unknown_start = synthetic("start-missing", None, "2026-12-03T18:02:00Z")
        unknown_end = synthetic("end-missing", "2026-12-03T18:00:00Z", None)
        opts = {"authorized": True, "observation": "SYNTHETIC"}
        for rows in permutations((observed, unknown_start, unknown_end)):
            with self.subTest(order=[row["runId"] for row in rows]):
                before = deepcopy(rows)
                result = summarize_runs(rows, **opts)
                self.assertEqual(result["verifiedUnits"], 3)
                self.assertEqual(result["summedRunSeconds"],
                                 {"total": None, "observedRuns": 1, "totalRuns": 3})
                self.assertEqual(result["observedIntervals"], {
                    "windowSeconds": None, "coveredSeconds": None,
                    "overlappingSeconds": None, "observedRuns": 1, "totalRuns": 3,
                })
                self.assertIsNone(result["unitsPerRunHour"])
                self.assertEqual(mobile_summary(rows, **opts)[1], "Measured duration: unknown")
                self.assertEqual(rows, before)

        measured = summarize_runs([observed], **opts)
        self.assertEqual(measured["summedRunSeconds"]["total"], 0)
        self.assertEqual(measured["observedIntervals"]["coveredSeconds"], 0)
        self.assertEqual(mobile_summary([observed], **opts)[1], "Measured duration: 0 s (sum of runs)")
