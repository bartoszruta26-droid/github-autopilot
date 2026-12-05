"""Regression tests for repair-first, bounded repeated roadmap selection."""
import unittest
from autopilot.profile_pass import plan_profile_pass
from autopilot.time_budget import start_budget

SHA="a"*40
START="2026-12-05T11:00:00+01:00"

def task(key,state="READY",deps=()):
    return dict(id=key,state=state,dependsOn=list(deps),acceptance=["test"],
                evidence=["verified"] if state=="DONE" else [])

class ProfilePassTests(unittest.TestCase):
    def pick(self,rows,roadmap,**kw):
        cp=dict(repository="o/r",branch="work",head=SHA,tasks=rows,
                timeBudget=start_budget(START,minutes=32))
        return plan_profile_pass(cp,roadmap=roadmap,repair_ids=[],pass_number=2,
                                 observed_head=SHA,observed_at=START,**kw)
    def test_repair_first_and_next_pass(self):
        rows=[task("old"),task("new")]
        roadmap=[("1","w","old"),("2","w","new")]
        cp=dict(repository="o/r",branch="work",head=SHA,tasks=rows,
                timeBudget=start_budget(START,minutes=32))
        opts=dict(roadmap=roadmap,repair_ids=["old"],pass_number=1,observed_head=SHA,observed_at=START)
        result=plan_profile_pass(cp,**opts)
        self.assertEqual((result["action"],result["taskId"]),("EXECUTE","old"))
        cp["tasks"][0]=task("old","DONE")
        result=plan_profile_pass(cp,**opts)
        self.assertEqual((result["action"],result["nextPassNumber"]),("NEXT_PASS",2))
        self.assertEqual(result["budget"]["deadlineAt"],cp["timeBudget"]["deadlineAt"])
    def test_bounds_and_no_invented_work(self):
        rows=[]
        roadmap=[]
        for v in range(5):
            for w in range(13):
                for t in range(13):
                    key=f"{v}/{w}/{t}"
                    rows.append(task(key))
                    roadmap.append((str(v),str(w),key))
        result=self.pick(rows,roadmap)
        self.assertEqual(len(result["selectedTaskIds"]),576)
        self.assertNotIn("4/0/0",result["selectedTaskIds"])
        self.assertNotIn("0/12/0",result["selectedTaskIds"])
        self.assertNotIn("0/0/12",result["selectedTaskIds"])
        self.assertEqual(result["commitTimeoutSeconds"],180)
    def test_verified_task_not_selected_and_cap_preserves_pending(self):
        rows=[task("old","DONE"),task("a")]
        r=[("1","w","old"),("1","w","a")]
        p=self.pick(rows,r,commit_counts={"a":8})
        self.assertEqual(p["action"],"NEXT_PASS")
        self.assertEqual(p["nextPassNumber"],3)
        self.assertFalse(p["terminal"])
        self.assertEqual(p["selectedTaskIds"],["a"])
    def test_pending_ci_precedes_batch_cap(self):
        p=self.pick([task("a","VERIFY")],[("1","w","a")],commit_counts={"a":8})
        self.assertEqual(p["action"],"VERIFY_REMOTE")
    def test_incomplete_or_noncontiguous_roadmap_rejected(self):
        rows=[task("a"),task("b"),task("c")]
        for r in ([("1","w","a")],
                  [("1","w","a"),("2","w","b"),("1","w","c")],
                  [("1","w","a"),("1","w","a"),("1","w","c")]):
            with self.subTest(r=r),self.assertRaises(ValueError):
                self.pick(rows,r)
    def test_all_done_complete(self):
        p=self.pick([task("a","DONE")],[("1","w","a")])
        self.assertEqual(p["action"],"COMPLETE")
    def test_expired_budget_never_admits_commit(self):
        cp=dict(repository="o/r",branch="work",head=SHA,tasks=[task("a")],
                timeBudget=start_budget(START,minutes=32))
        p=plan_profile_pass(cp,roadmap=[("1","w","a")],repair_ids=[],pass_number=2,
                            observed_head=SHA,observed_at="2026-12-05T11:32:00+01:00")
        self.assertEqual(p["action"],"TIME_END")
        self.assertEqual(p["commitTimeoutSeconds"],0)
