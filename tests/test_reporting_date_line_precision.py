"""A synthetic report crosses UTC midnight despite reversed local dates."""
from copy import deepcopy
import unittest

from autopilot.run_reporting import METRICS, mobile_summary, summarize_runs


class DateLinePrecisionTests(unittest.TestCase):
    def test_opposite_offsets_keep_a_millisecond_and_reject_reversed_instants(self):
        sha = "a" * 40
        before = dict(version=1, repository="fixture/report", branch="dev",
                      sessionId="fixture-time", head=sha, checkpointRevision=0,
                      tasks=[])
        row = dict(runId="date-line", baseline=before, checkpoint=deepcopy(before),
                   observedHead=sha, verifiedIds=[],
                   startedAt="2027-01-01T13:59:59.999500+14:00",
                   endedAt="2026-12-31T14:00:00.000500-10:00",
                   termination="BATCH_END", terminationRef="fixture-stop",
                   metrics=dict.fromkeys(METRICS), observation="SYNTHETIC",
                   evidenceRef="fixture-proof")
        options = dict(authorized=True, observation="SYNTHETIC")
        actual = summarize_runs([row], **options)
        self.assertEqual(actual["summedRunSeconds"]["total"], 0.001)
        self.assertIn("Measured duration: 0.001 s (sum of runs)",
                      mobile_summary([row], **options))
        utc = dict(row, startedAt="2026-12-31T23:59:59.999500Z",
                   endedAt="2027-01-01T00:00:00.000500Z")
        self.assertEqual(actual, summarize_runs([utc], **options))
        reversed_row = dict(row, endedAt="2026-12-31T13:59:59.999499-10:00")
        with self.assertRaisesRegex(ValueError, "Observed clock regressed"):
            summarize_runs([reversed_row], **options)
