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
        self.assertEqual(len(result["selectedTaskIds"]),144)
        self.assertNotIn("1/0/0",result["selectedTaskIds"])
        self.assertNotIn("0/12/0",result["selectedTaskIds"])
        self.assertNotIn("0/0/12",result["selectedTaskIds"])
        self.assertEqual(result["commitTimeoutSeconds"],480)
    def test_verified_task_not_selected_and_cap_preserves_pending(self):
        rows=[task("old","DONE"),task("a")]
        r=[("1","w","old"),("1","w","a")]
        p=self.pick(rows,r,commit_counts={"a":12})
        self.assertEqual(p["action"],"NEXT_PASS")
        self.assertEqual(p["nextPassNumber"],3)
        self.assertFalse(p["terminal"])
        self.assertEqual(p["selectedTaskIds"],["a"])
    def test_pending_ci_precedes_batch_cap(self):
        p=self.pick([task("a","VERIFY")],[("1","w","a")],commit_counts={"a":12})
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

    def test_frozen_development_window_does_not_recompute_membership(self):
        from unittest.mock import patch
        from autopilot import profile_pass
        rows = [task("a"), task("b", deps=("a",)), task("c")]
        roadmap = [("1", "w", key) for key in ("a", "b", "c")]
        with patch.object(profile_pass, "_development_members",
                          wraps=profile_pass._development_members) as select:
            first = self.pick(rows, roadmap, tasks=2)
            self.assertEqual(select.call_count, 1)
            rows[0] = task("a", "DONE")
            resumed = self.pick(rows, roadmap, tasks=2,
                                pass_window=first["passWindow"])
            self.assertEqual(resumed["passWindow"], first["passWindow"])
            self.assertEqual(resumed["selectedTaskIds"], ["b"])
            self.assertEqual(resumed["taskId"], "b")
            self.assertEqual(select.call_count, 1)

    def test_persisted_window_does_not_slide_when_version_completed(self):
        rows=[task("a"),task("b"),task("c"),task("d"),task("e")]
        roadmap=[(str(i),"w",row["id"]) for i,row in enumerate(rows)]
        first=self.pick(rows,roadmap,versions=4)
        self.assertEqual(first["passWindow"]["taskIds"],["a","b","c","d"])
        rows[0]=task("a","DONE")
        second=self.pick(rows,roadmap,versions=4,pass_window=first["passWindow"])
        self.assertEqual(second["selectedTaskIds"],["b","c","d"])
        self.assertEqual(second["passWindow"],first["passWindow"])
        rows[:4]=[task(key,"DONE") for key in ("a","b","c","d")]
        end=self.pick(rows,roadmap,versions=4,pass_window=first["passWindow"])
        self.assertEqual(end["action"],"NEXT_PASS")
        self.assertEqual(end["nextPassNumber"],3)
        self.assertEqual(end["selectedTaskIds"],[])

    def test_window_requires_integer_scope_values(self):
        from copy import deepcopy
        rows = [task("a")]
        roadmap = [("1", "w", "a")]
        window = self.pick(rows, roadmap)["passWindow"]
        for field, value in (("passNumber", 2.0),
                             ("bounds", [True, 12, 12, 12]),
                             ("bounds", [1, 12.0, 12, 12])):
            with self.subTest(field=field, value=value):
                invalid = deepcopy(window)
                invalid["scope"][field] = value
                with self.assertRaisesRegex(ValueError, "Pass window identity"):
                    self.pick(rows, roadmap, pass_window=invalid)

    def test_checkpoint_window_requires_integer_pass_number(self):
        from copy import deepcopy
        from autopilot.checkpoint import validate_checkpoint
        cp = dict(repository="o/r", branch="work", head=SHA,
                  tasks=[task("a")], timeBudget=start_budget(START, minutes=32))
        for number, invalid_number in ((1, True), (2, 2.0)):
            with self.subTest(number=number, invalid=invalid_number):
                window = plan_profile_pass(cp, roadmap=[("1", "w", "a")],
                    repair_ids=["a"], pass_number=number, observed_head=SHA,
                    observed_at=START)["passWindow"]
                saved = deepcopy(cp)
                saved["profilePass"] = dict(passNumber=number, passWindow=window,
                                            commitCounts={})
                self.assertTrue(validate_checkpoint(saved))
                saved["profilePass"]["passWindow"]["scope"]["passNumber"] = invalid_number
                with self.assertRaisesRegex(ValueError, "profile scope"):
                    validate_checkpoint(saved)

    def test_window_rejects_changed_bounds_and_unknown_members(self):
        import copy
        rows=[task("a"),task("b")]
        roadmap=[("1","w","a"),("2","w","b")]
        window=self.pick(rows,roadmap)["passWindow"]
        with self.assertRaises(ValueError):
            self.pick(rows,roadmap,versions=2,pass_window=window)
        invalid=copy.deepcopy(window)
        invalid["taskIds"].append("unknown")
        with self.assertRaises(ValueError):
            self.pick(rows,roadmap,pass_window=invalid)
        invalid=copy.deepcopy(window)
        invalid["taskIds"].append("b")
        invalid["taskIds"].reverse()
        with self.assertRaises(ValueError):
            self.pick(rows,roadmap,pass_window=invalid)

    def test_repair_admits_transitive_prerequisites_outside_repair_ids(self):
        rows=[task("repair",deps=("middle",)),task("middle",deps=("base",)),
              task("base"),task("unrelated")]
        roadmap=[("1","w",key) for key in ("repair","middle","base","unrelated")]
        cp=dict(repository="o/r",branch="work",head=SHA,tasks=rows,
                timeBudget=start_budget(START,minutes=32))
        opts=dict(roadmap=roadmap,repair_ids=["repair"],pass_number=1,
                  observed_head=SHA,observed_at=START)
        first=plan_profile_pass(cp,**opts)
        self.assertEqual((first["action"],first["taskId"]),("EXECUTE","base"))
        self.assertEqual(first["passWindow"]["taskIds"],["repair"])
        opts["pass_window"]=first["passWindow"]
        cp["tasks"][2]=task("base","DONE")
        second=plan_profile_pass(cp,**opts)
        self.assertEqual((second["action"],second["taskId"]),("EXECUTE","middle"))
        cp["tasks"][1]=task("middle","DONE",deps=("base",))
        third=plan_profile_pass(cp,**opts)
        self.assertEqual((third["action"],third["taskId"]),("EXECUTE","repair"))
        self.assertEqual(third["passWindow"],first["passWindow"])
        self.assertEqual(third["budget"]["deadlineAt"],first["budget"]["deadlineAt"])

    def test_repair_prerequisite_does_not_bypass_explicit_block_or_cap(self):
        rows=[task("repair",deps=("base",)),task("base"),task("unrelated")]
        cp=dict(repository="o/r",branch="work",head=SHA,tasks=rows,
                timeBudget=start_budget(START,minutes=32))
        opts=dict(roadmap=[("1","w",r["id"]) for r in rows],repair_ids=["repair"],
                  pass_number=1,observed_head=SHA,observed_at=START)
        for extra in ({"blocked_tasks":["base"]},{"commit_counts":{"base":12}}):
            with self.subTest(extra=extra):
                decision=plan_profile_pass(cp,**opts,**extra)
                self.assertEqual(decision["action"],"REVIEW_REPAIR_BLOCKERS")
                self.assertIsNone(decision["taskId"])

    def test_development_task_cap_admits_prerequisite_before_dependent(self):
        rows=[task("dependent",deps=("base",)),task("base")]
        roadmap=[("1","w","dependent"),("1","w","base")]
        first=self.pick(rows,roadmap,tasks=1)
        self.assertEqual((first["action"],first["taskId"]),("EXECUTE","base"))
        self.assertEqual(first["passWindow"]["taskIds"],["base"])
        rows[1]=task("base","DONE")
        end=self.pick(rows,roadmap,tasks=1,pass_window=first["passWindow"])
        self.assertEqual(end["action"],"NEXT_PASS")
        next_window=self.pick(rows,roadmap,tasks=1)
        self.assertEqual(next_window["taskId"],"dependent")

    def test_development_cross_work_cap_defers_unsatisfied_dependent(self):
        rows=[task("dependent",deps=("base",)),task("first"),task("base")]
        roadmap=[("1","a","dependent"),("1","b","first"),("1","b","base")]
        first=self.pick(rows,roadmap,tasks=1)
        self.assertEqual(first["action"],"EXECUTE")
        self.assertNotIn("dependent",first["selectedTaskIds"])
        self.assertEqual(len(first["selectedTaskIds"]),1)
        selected=first["taskId"]
        rows[1 if selected=="first" else 2]=task(selected,"DONE")
        self.assertEqual(self.pick(rows,roadmap,tasks=1,pass_window=first["passWindow"])["action"],
                         "NEXT_PASS")

    def test_fresh_window_prefers_eligible_work_over_blocked_slot(self):
        for first, options in (
            (task("blocked", "BLOCKED"), {}),
            (task("blocked"), {"blocked_tasks": ["blocked"]}),
            ({**task("blocked"), "attempts": 3}, {}),
            ({**task("blocked"), "externalDependsOn": ["other/repo#remote"]}, {}),
        ):
            with self.subTest(first=first, options=options):
                rows = [first, task("ready"), task("later")]
                roadmap = [("1", "w", "blocked"), ("1", "w", "ready"),
                           ("2", "w", "later")]
                p = self.pick(rows, roadmap, tasks=1, **options)
                self.assertEqual((p["action"], p["taskId"]), ("EXECUTE", "ready"))
                self.assertEqual(p["passWindow"]["taskIds"], ["ready"])
                rows[1] = task("ready", "DONE")
                end = self.pick(rows, roadmap, tasks=1,
                                pass_window=p["passWindow"], **options)
                self.assertEqual(end["action"], "NEXT_PASS")
                blocked = self.pick(rows, roadmap, tasks=1, **options)
                self.assertEqual(blocked["action"], "REVIEW_BATCH_BLOCKERS")
                self.assertEqual(blocked["selectedTaskIds"], ["blocked"])

    def test_development_does_not_expand_allowed_version_window(self):
        rows=[task("dependent",deps=("base",)),task("base")]
        roadmap=[("1","w","dependent"),("2","w","base")]
        result=self.pick(rows,roadmap,versions=1)
        self.assertEqual(result["action"],"REVIEW_BATCH_BLOCKERS")
        self.assertEqual(result["selectedTaskIds"],["dependent"])
        self.assertIsNone(result["taskId"])

    def test_default_single_version_until_every_work_is_done(self):
        rows=[task("a"),task("b"),task("c")]
        roadmap=[("1","w1","a"),("1","w2","b"),("2","w","c")]
        first=self.pick(rows,roadmap,works=1)
        self.assertEqual(first["selectedTaskIds"],["a"])
        self.assertEqual(first["passWindow"]["scope"]["bounds"],[1,1,12,12])
        rows[0]=task("a","DONE")
        self.assertEqual(self.pick(rows,roadmap,works=1,pass_window=first["passWindow"])["action"],"NEXT_PASS")
        second=self.pick(rows,roadmap,works=1)
        self.assertEqual(second["selectedTaskIds"],["b"])
        rows[1]=task("b","DONE")
        self.assertEqual(self.pick(rows,roadmap,works=1,pass_window=second["passWindow"])["action"],"NEXT_PASS")
        third=self.pick(rows,roadmap,works=1)
        self.assertEqual(third["selectedTaskIds"],["c"])

    def test_blocked_current_version_does_not_skip_to_later_ready_version(self):
        rows=[task("a",deps=("c",)),task("b"),task("c")]
        roadmap=[("1","w","a"),("1","w","b"),("2","w","c")]
        self.assertEqual(self.pick(rows,roadmap)["taskId"],"b")
        rows[1]=task("b","DONE")
        result=self.pick(rows,roadmap)
        self.assertEqual(result["action"],"REVIEW_BATCH_BLOCKERS")
        self.assertEqual(result["selectedTaskIds"],["a"])


    def test_single_pass_capacity_is_per_window_not_completed_work(self):
        rows=[task("a"),task("b"),task("c")]
        roadmap=[("1","w","a"),("1","w","b"),("2","w","c")]
        first=self.pick(rows,roadmap)
        self.assertEqual(first["versionTargets"],[{"version":"1","targetPasses":1,
            "worksPerPass":12,"tasksPerWork":12,"commitsPerTask":12,
            "targetWorkSlots":12,"targetTaskSlots":144,"targetCommitSlots":1728,
            "remainingTasks":2}])
        rows[0]=task("a","DONE")
        rows[1]=task("b","DONE")
        end=self.pick(rows,roadmap,pass_window=first["passWindow"])
        self.assertEqual(end["versionTargets"][0]["remainingTasks"],0)
        self.assertEqual(end["action"],"NEXT_PASS")
        next_version=self.pick(rows,roadmap)
        self.assertEqual(next_version["versionTargets"][0]["version"],"2")
        self.assertEqual(next_version["versionTargets"][0]["remainingTasks"],1)

    def test_capacity_respects_explicit_bounds_and_does_not_invent_tasks(self):
        first=self.pick([task("a")],[("1","w","a")],works=2,tasks=3,commits=5)
        self.assertEqual(first["versionTargets"][0]["targetCommitSlots"],30)
        self.assertEqual(first["selectedTaskIds"],["a"])
        self.assertEqual(self.pick([task("a","DONE")],[("1","w","a")])["versionTargets"],[])
