"""Compact telemetry must not group reads across distinct evidence scopes."""
from copy import deepcopy
import unittest

from autopilot.verbose import operation_event, presentation_batches


class TelemetryEvidenceBoundaryTest(unittest.TestCase):
    def test_evidence_boundaries_survive_compact_mobile_presentation(self):
        initial = dict(goal_id="goal-a", task_id="task-a", integration="fixture-a",
                       commit_sha="a"*40, target_units=4)
        for changed in ({"goal_id": "goal-b"}, {"task_id": "task-b"},
                        {"integration": "fixture-b"}, {"commit_sha": "b"*40}):
            with self.subTest(changed=changed):
                scopes = [initial, initial, {**initial, **changed}, {**initial, **changed}]
                events = [
                    operation_event(sequence=i, operation="fetch_file",
                                    status="CACHE_HIT" if i % 2 == 0 else "SUCCESS",
                                    verified_units=1, evidence=[f"synthetic-observation-{i}"],
                                    next_operation="read next item", **scope)
                    for i, scope in zip((3, 8, 19, 25), scopes)
                ]
                before = deepcopy(events)
                result = presentation_batches(events, verbose=1, debug=4, max_batch=8)
                self.assertEqual(result["batches"], [
                    {"kind": "READ_BATCH", "sequences": [3, 8]},
                    {"kind": "READ_BATCH", "sequences": [19, 25]},
                ])
                self.assertEqual(result["summary"],
                                 {"operations":4, "verifiedUnits":1, "targetUnits":4})
                self.assertEqual(events, before)
