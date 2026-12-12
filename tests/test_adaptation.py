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

    def test_outcome_preserves_profile_progress_across_run_snapshots(self):
        from autopilot.time_budget import start_budget
        before = cp(task("old"), timeBudget=start_budget("2026-12-12T10:00:00Z", minutes=5),
                    profilePass=dict(passNumber=3, passWindow=None, commitCounts={}))
        for number in (None, 2):
            after = deepcopy(before)
            if number is None:
                del after["profilePass"]
            else:
                after["profilePass"]["passNumber"] = number
            with self.subTest(number=number), self.assertRaisesRegex(ValueError, "profile pass"):
                self.record(before, after, [])
        later = deepcopy(before)
        later["profilePass"]["passNumber"] = 5
        self.assertEqual(self.record(before, later, [])["profilePass"], later["profilePass"])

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

    def test_outcome_preserves_the_original_budget_and_clock_progress(self):
        budget = {"startedAt": "2026-12-10T10:00:00Z",
                  "deadlineAt": "2026-12-10T10:05:00Z",
                  "lastObservedAt": "2026-12-10T10:02:00Z"}
        before = cp(task("new", "READY"), timeBudget=budget)
        for change in (None, {"startedAt": "2026-12-10T10:01:00Z"},
                       {"deadlineAt": "2026-12-10T10:06:00Z"},
                       {"lastObservedAt": "2026-12-10T10:01:00Z"}):
            after = cp(task("new"))
            if change is not None:
                after["timeBudget"] = {**budget, **change}
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.record(before, after, ["new"])
        advanced = {**budget, "deadlineAt": "2026-12-10T11:05:00+01:00",
                    "lastObservedAt": "2026-12-10T10:04:00Z"}
        result = self.record(before, cp(task("new"), timeBudget=advanced), ["new"])
        self.assertEqual(result["timeBudget"], advanced)


class StartedHistoryAdaptationTests(unittest.TestCase):
    def assert_rejected_change(self, before, change, ids=("new",)):
        after=deepcopy(before)
        after["tasks"][-1].update(state="DONE", evidence=["original", "readback"])
        change(after)
        with self.assertRaises(ValueError):
            record_run_outcome(before,after,verified_ids=list(ids),observed_head=SHA,target=1)

    def test_started_acceptance_and_dependencies_cannot_change(self):
        before=cp(task("source"),{**task("new","ACTIVE"),"dependsOn":["source"],
                    "evidence":["original"]})
        for change in ({"acceptance":["weaker"]},{"dependsOn":[]}):
            with self.subTest(change=change):
                self.assert_rejected_change(before,lambda x:x["tasks"][-1].update(change))

    def test_started_evidence_cannot_be_replaced(self):
        before=cp({**task("new","VERIFY"),"evidence":["original"]})
        self.assert_rejected_change(before,lambda x:x["tasks"][-1].update(evidence=["replacement"]))

    def test_pending_commit_identity_cannot_change_or_disappear(self):
        before=cp({**task("new","VERIFY"),"commitSha":NEW,"evidence":["original"]})
        for change in (lambda x:x["tasks"][-1].update(commitSha=SHA),
                       lambda x:x["tasks"][-1].pop("commitSha")):
            self.assert_rejected_change(before,change)

    def test_started_operation_key_and_attempts_cannot_regress(self):
        before=cp({**task("new","ACTIVE"),"operationKey":"known","attempts":2})
        for change in (lambda x:x["tasks"][-1].update(operationKey="replacement"),
                       lambda x:x["tasks"][-1].pop("operationKey"),
                       lambda x:x["tasks"][-1].update(attempts=1),
                       lambda x:x["tasks"][-1].pop("attempts")):
            self.assert_rejected_change(before,change)

    def test_evidenced_blocked_task_cannot_disappear_from_outcome(self):
        before=cp({**task("blocked","BLOCKED"),"evidence":["timeout"]},task("new","READY"))
        self.assert_rejected_change(before,lambda x:x["tasks"].pop(0))

    def test_planned_operation_identity_cannot_change(self):
        before=cp({**task("new","READY"),"operationKey":"planned"})
        self.assert_rejected_change(before,lambda x:x["tasks"][-1].update(operationKey="replacement"))

    def test_valid_completion_preserves_history_and_may_append_evidence(self):
        before=cp({**task("new","VERIFY"),"commitSha":NEW,"operationKey":"known",
                   "attempts":1,"evidence":["original"]})
        after=deepcopy(before)
        after["tasks"][0].update(state="DONE",attempts=2,evidence=["original","readback"])
        outcome=record_run_outcome(before,after,verified_ids=["new"],observed_head=SHA,target=1)
        self.assertEqual(outcome["adaptation"]["nextTarget"],2)
        self.assertEqual(outcome["tasks"],after["tasks"])

    def test_unstarted_acceptance_may_be_replanned(self):
        before=cp(task("new","READY"))
        after=cp({**task("new"),"acceptance":["revised before execution"]})
        outcome=record_run_outcome(before,after,verified_ids=["new"],observed_head=SHA,target=1)
        self.assertEqual(outcome["adaptation"]["nextTarget"],2)
