import unittest
from autopilot.parallel_wave import plan_wave

def task(tid,**kw):
    return {"taskId":tid,"repository":"Owner/Repo","branch":"dev","head":"a"*40,
            "observedHead":"a"*40,"dependenciesVerified":True,"priority":1,**kw}

def worker(wid,**kw):
    return {"workerId":wid,"available":True,"authorized":True,**kw}

class ParallelWaveTests(unittest.TestCase):
    def plan(self,tasks,workers,**kw):
        return plan_wave(tasks,workers,**{"max_parallel":3,"authorized":True,**kw})

    def test_only_independent_branches_and_distinct_observed_workers(self):
        r=self.plan([task("one"),task("two"),task("three",branch="other")],
                    [worker("w1"),worker("w2"),worker("w3",available=False)])
        self.assertEqual([x["taskId"] for x in r["assignments"]],["one","three"])
        self.assertEqual(r["deferred"]["two"],"BRANCH_OCCUPIED")
        self.assertEqual(r["execution"],"ADVISORY_ONLY")
        self.assertEqual(r["observedAvailableWorkers"],2)

    def test_stale_dependency_and_occupied_branch_not_assigned(self):
        r=self.plan([task("a",observedHead="b"*40),task("b",dependenciesVerified=False),
                     task("c"),task("d",branch="other")],[worker("w")],occupied=[("owner/repo","dev")])
        self.assertEqual(r["deferred"],{"a":"HEAD_CHANGED","b":"DEPENDENCY_UNVERIFIED","c":"BRANCH_OCCUPIED"})
        self.assertEqual(r["assignments"][0]["taskId"],"d")

    def test_no_worker_never_creates_a_slot_and_duplicate_identity_rejected(self):
        self.assertEqual(self.plan([task("a")],[])["deferred"],{"a":"NO_OBSERVED_SLOT"})
        with self.assertRaises(ValueError):
            self.plan([task("a")],[worker("w"),worker("w")])
        with self.assertRaises(PermissionError):
            self.plan([],[],authorized=False)

    def test_observed_budget_limits_wave_without_inventing_provider_capacity(self):
        tasks=[task("a",branch="a"),task("b",branch="b"),task("c",branch="c"),task("d",branch="d")]
        r=self.plan(tasks,[worker("w1"),worker("w2")],remaining_seconds=30,
                    reserve_seconds=5,remaining_starts=1,estimates={"b":26,"c":25,"d":1})
        self.assertEqual(r["deferred"],{"a":"ESTIMATE_MISSING","b":"TIME_FIT","d":"START_LIMIT"})
        self.assertEqual(r["assignments"][0]["taskId"],"c")
        with self.assertRaises(ValueError):
            self.plan(tasks,[],remaining_starts=True)
