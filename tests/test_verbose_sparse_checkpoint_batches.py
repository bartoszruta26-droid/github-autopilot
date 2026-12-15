"""Compact telemetry references observed reads without swallowing checkpoints."""
from copy import deepcopy
import unittest

from autopilot.verbose import operation_event, presentation_batches


class SparseCheckpointBatches(unittest.TestCase):
    def test_full_batch_and_checkpoint_preserve_sparse_observations(self):
        sequences=[2,5,8,11,14,16,20,24,30,35]
        events=[operation_event(sequence=n,goal_id="fixture-goal",task_id="fixture-task",
                                integration="GitHub",operation="fetch_file",status="SUCCESS",
                                verified_units=1,target_units=10,evidence=["fixture read"],
                                commit_sha="a"*40,next_operation="compare fixture")
                for n in sequences]
        original=deepcopy(events)
        view=presentation_batches(events,verbose=1,checkpoint_sequences=[16],max_batch=3)
        self.assertEqual(view["batches"],[
            {"kind":"READ_BATCH","sequences":[2,5,8]},
            {"kind":"READ_BATCH","sequences":[11,14]},
            {"kind":"EVENT","sequences":[16]},
            {"kind":"READ_BATCH","sequences":[20,24,30]},
            {"kind":"EVENT","sequences":[35]},
        ])
        self.assertEqual([n for batch in view["batches"] for n in batch["sequences"]], sequences)
        self.assertEqual(view["summary"]["operations"],len(sequences))
        self.assertEqual(view["summary"]["verifiedUnits"],1)
        self.assertEqual(events,original)
