import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from autopilot.checkpoint import save_checkpoint_file, load_checkpoint_file
from autopilot.profile_step import select_profile_step
from autopilot.time_budget import start_budget

SHA="a"*40
START="2026-12-05T12:00:00Z"


class ProfileStepTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"checkpoint.json"
        cp=dict(repository="o/r",branch="work",head=SHA,checkpointRevision=0,
                timeBudget=start_budget(START,minutes=32),
                tasks=[dict(id=k,state="READY",dependsOn=[],acceptance=["test"],evidence=[])
                       for k in ("old","new")])
        save_checkpoint_file(cp,self.path)

    def select(self,**kw):
        return select_profile_step(self.path,**dict({"roadmap":[("1","w","old"),("2","w","new")],
            "repair_ids":["old"],"observed_head":SHA,"observed_at":START},**kw))

    def test_repair_window_persists_and_transition_keeps_deadline(self):
        first=self.select()
        self.assertEqual((first["action"],first["taskId"]),("EXECUTE","old"))
        cp=load_checkpoint_file(self.path)
        self.assertEqual(cp["profilePass"]["passWindow"]["taskIds"],["old"])
        deadline=cp["timeBudget"]["deadlineAt"]
        cp["tasks"][0].update(state="DONE",evidence=["verified"])
        cp["checkpointRevision"]+=1
        save_checkpoint_file(cp,self.path,expected_revision=1)
        self.assertEqual(self.select()["action"],"NEXT_PASS")
        self.assertEqual(self.select()["taskId"],"new")
        cp=load_checkpoint_file(self.path)
        self.assertEqual(cp["timeBudget"]["deadlineAt"],deadline)
        self.assertEqual(cp["profilePass"]["passNumber"],2)

    def test_count_regression_and_stale_revision(self):
        self.select(commit_counts={"old":1})
        with self.assertRaises(ValueError):
            self.select(commit_counts={"old":0})
        with patch("autopilot.profile_step.save_checkpoint_file",side_effect=ValueError("Stale checkpoint revision")):
            with self.assertRaisesRegex(ValueError,"Stale checkpoint"):
                self.select()
        self.assertEqual(load_checkpoint_file(self.path)["profilePass"]["commitCounts"],{"old":1})

    def test_unknown_head_or_clock_does_not_write(self):
        before=self.path.read_bytes()
        self.assertEqual(self.select(observed_head=None)["action"],"OBSERVE_HEAD")
        self.assertEqual(self.select(observed_at=None)["action"],"OBSERVE_CLOCK")
        self.assertEqual(self.path.read_bytes(),before)


    def test_generic_writer_cannot_remove_or_reset_profile(self):
        self.select(commit_counts={"old":1})
        original=load_checkpoint_file(self.path)
        from copy import deepcopy
        for mutation in ("remove","counts","jump","window"):
            cp=deepcopy(original)
            cp["checkpointRevision"]+=1
            if mutation=="remove":
                del cp["profilePass"]
            elif mutation=="counts":
                cp["profilePass"]["commitCounts"]={}
            elif mutation=="jump":
                cp["profilePass"].update(passNumber=3,passWindow=None,commitCounts={})
            else:
                cp["profilePass"]["passWindow"]["taskIds"]=[]
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                save_checkpoint_file(cp,self.path,expected_revision=1)

    def test_no_repairs_records_empty_window_before_advancing(self):
        self.assertEqual(self.select(repair_ids=[])["action"],"RECHECK_PASS")
        self.assertEqual(self.select(repair_ids=[])["action"],"NEXT_PASS")
        self.assertEqual(self.select(repair_ids=[])["action"],"EXECUTE")

    def test_legacy_window_inherits_all_bounds_without_rewriting(self):
        first=self.select(versions=4,works=3,tasks=2,commits=8)
        self.assertEqual(first["passWindow"]["scope"]["bounds"],[4,3,2,8])
        second=self.select()
        self.assertEqual(second["passWindow"],first["passWindow"])
        with self.assertRaises(ValueError):
            self.select(versions=1)
