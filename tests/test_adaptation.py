"""Run adaptation must use newly verified work, not historical DONE totals."""
from copy import deepcopy
import tempfile
from pathlib import Path
import unittest

from autopilot.continuity import record_run_outcome
from autopilot.checkpoint import advance_revision, load_checkpoint_file, save_checkpoint_file, restored_target

SHA = "a" * 40
NEW = "b" * 40

def task(key, state="DONE"):
    return {"id":key,"state":state,"dependsOn":[],"acceptance":["verified"],
            "evidence":["proof:"+key] if state=="DONE" else []}

def cp(*tasks, **kw):
    return {"version":1,"repository":"o/r","branch":"work","head":SHA,
            "sessionId":"opaque-test-session","tasks":list(tasks),**kw}

class AdaptationOutcomeTests(unittest.TestCase):
    def record(self, before, after, ids, **kw):
        return record_run_outcome(before,after,verified_ids=ids,
                                  **{"observed_head":after["head"],**kw})

    def test_only_new_done_units_increase_target(self):
        before=cp(task("old"),task("new","READY"))
        after=cp(task("old"),task("new"),head=NEW)
        result=self.record(before,after,["new"],target=1)
        self.assertEqual(result["adaptation"]["verifiedUnits"],1)
        self.assertEqual(result["adaptation"]["nextTarget"],2)
        self.assertNotIn("adaptation",after)

    def test_historical_duplicate_or_unverified_work_cannot_count(self):
        before=cp(task("old"),task("new","READY"))
        after=cp(task("old"),task("new"))
        for ids in (["old"],["old","new"],["new","new"],["unknown"],[]):
            with self.subTest(ids=ids),self.assertRaises(ValueError):
                self.record(before,after,ids,target=1)
        with self.assertRaises(ValueError):
            self.record(before,before,["new"],target=1)

    def test_stale_or_missing_head_rejected(self):
        before=cp(task("new","READY"))
        after=cp(task("new"),head=NEW)
        for head in (None,SHA):
            with self.subTest(head=head),self.assertRaises(ValueError):
                self.record(before,after,["new"],observed_head=head)

    def test_identity_change_or_lost_history_rejected(self):
        before=cp(task("old"))
        for after in (cp(task("old"),repository="o/other"),
                      cp(task("old"),sessionId="other"),
                      cp(task("old"),branch="other"),cp(),
                      cp(task("old","READY"))):
            with self.subTest(after=after),self.assertRaises(ValueError):
                self.record(before,after,[])

    def test_incomplete_external_failure_and_regression(self):
        before=cp(task("new","READY"))
        after=cp(task("new"))
        for flags,expected in (({},24),({"external_failure":True},24),
                               ({"overloaded":True},23),({"regressions":1},23),
                               ({"interventions":1},24)):
            with self.subTest(flags=flags):
                self.assertEqual(self.record(before,after,["new"],**flags)
                                 ["adaptation"]["nextTarget"],expected)

    def test_saved_outcome_reloads_and_repeated_record_is_idempotent(self):
        before=cp(task("old"),task("new","READY"))
        after=cp(task("old"),task("new"))
        outcome=self.record(before,after,["new"],target=1)
        self.assertEqual(self.record(before,outcome,["new"],target=1),outcome)
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"checkpoint.json"
            save_checkpoint_file(before,path)
            save_checkpoint_file(advance_revision(outcome,0),path,expected_revision=0)
            loaded=load_checkpoint_file(path)
            self.assertEqual(restored_target(loaded),2)
            later=deepcopy(loaded)
            later["tasks"].append(task("second"))
            self.assertEqual(self.record(loaded,later,["second"])["adaptation"]["nextTarget"],2)

    def test_preexisting_outcome_cannot_be_replaced_using_old_baseline(self):
        before=cp(task("new","READY"))
        after=self.record(before,cp(task("new")),["new"],target=1)
        with self.assertRaises(ValueError):
            self.record(before,after,["new"],target=2)
