"""Durable retry counters survive unrelated queue changes and local reload."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autopilot.checkpoint import load_checkpoint_file, plan_resume, save_checkpoint_file


class RetryCounterAfterReloadTest(unittest.TestCase):
    def test_exhausted_counter_is_not_reset_by_unrelated_work(self):
        head = "a"*40
        exhausted = {"id":"spent","state":"BLOCKED","dependsOn":[],
                     "attempts":3,"operationKey":"synthetic-op",
                     "acceptance":["check"],"evidence":["synthetic last attempt"]}
        snapshot = {"version":1,"checkpointRevision":0,"repository":"demo/example",
                    "branch":"work","head":head,"tasks":[exhausted]}
        with TemporaryDirectory() as temp:
            path = Path(temp)/"queue.json"
            save_checkpoint_file(snapshot,path)
            previous = path.read_bytes()
            for mode in ("reduce","omit"):
                with self.subTest(mode=mode):
                    draft = deepcopy(snapshot)
                    draft["checkpointRevision"] = 1
                    if mode == "reduce":
                        draft["tasks"][0]["attempts"] = 2
                    else:
                        del draft["tasks"][0]["attempts"]
                    with self.assertRaisesRegex(ValueError,"attempt counter"):
                        save_checkpoint_file(draft,path,expected_revision=0)
                    self.assertEqual(path.read_bytes(),previous)
            updated = deepcopy(load_checkpoint_file(path))
            updated["checkpointRevision"] = 1
            updated["tasks"].append({"id":"independent","state":"READY","dependsOn":[],
                                     "acceptance":["other check"],"evidence":[]})
            save_checkpoint_file(updated,path,expected_revision=0)
            restored = load_checkpoint_file(path)
            self.assertEqual(restored["tasks"][0],exhausted)
            self.assertEqual(plan_resume(restored,observed_head=head),
                             {"action":"EXECUTE","taskId":"independent"})
