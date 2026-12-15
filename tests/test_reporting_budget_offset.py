"""Recorded run telemetry must preserve the same observed budget across offsets."""
from copy import deepcopy
import unittest

from autopilot.run_reporting import METRICS, mobile_summary, summarize_runs

START = "2026-12-03T18:00:00Z"
HEAD = "a" * 40
NEXT = "b" * 40


def fixture():
    before = dict(
        version=1, repository="example/project", branch="fixture", sessionId="synthetic",
        head=HEAD, checkpointRevision=0,
        tasks=[dict(id="review", state="READY", dependsOn=[], acceptance=["check"], evidence=[])],
        timeBudget=dict(startedAt=START, deadlineAt="2026-12-03T18:05:00Z",
                        lastObservedAt="2026-12-03T18:01:00Z"),
    )
    after = deepcopy(before)
    after.update(head=NEXT, checkpointRevision=1)
    after["tasks"][0].update(state="DONE", evidence=["synthetic receipt"])
    after["timeBudget"] = dict(startedAt="2026-12-03T14:30:00-03:30",
                               deadlineAt="2026-12-03T14:35:00-03:30",
                               lastObservedAt="2026-12-03T14:32:00-03:30")
    return dict(runId="fixture-run", baseline=before, checkpoint=after, observedHead=NEXT,
                verifiedIds=["review"], startedAt=START, endedAt="2026-12-03T14:32:00-03:30",
                termination="COMPLETE", terminationRef="fixture-stop", metrics=dict.fromkeys(METRICS),
                observation="SYNTHETIC", evidenceRef="fixture-proof")


class RunBudgetUnitsTest(unittest.TestCase):
    def test_equivalent_offset_does_not_change_measured_duration(self):
        record = fixture()
        before = deepcopy(record)
        summary = summarize_runs([record], authorized=True, observation="SYNTHETIC")
        self.assertEqual(summary["verifiedUnits"], 1)
        self.assertEqual(summary["summedRunSeconds"], dict(total=120, observedRuns=1, totalRuns=1))
        self.assertEqual(summary["observedIntervals"], dict(windowSeconds=120,
            coveredSeconds=120, overlappingSeconds=0, observedRuns=1, totalRuns=1))
        self.assertEqual(mobile_summary([record], authorized=True, observation="SYNTHETIC")[1],
                         "Measured duration: 120 s (sum of runs)")
        self.assertEqual(record, before)

    def test_rewritten_deadline_or_regressed_observation_is_not_reported(self):
        for field, value in (
            ("deadlineAt", "2026-12-03T14:35:01-03:30"),
            ("startedAt", "2026-12-03T14:29:59-03:30"),
            ("lastObservedAt", "2026-12-03T14:30:59-03:30"),
        ):
            with self.subTest(field=field):
                record = fixture()
                record["checkpoint"]["timeBudget"][field] = value
                with self.assertRaisesRegex(ValueError, "Saved time budget changed"):
                    mobile_summary([record], authorized=True, observation="SYNTHETIC")
