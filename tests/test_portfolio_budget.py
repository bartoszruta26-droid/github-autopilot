import unittest
from copy import deepcopy
from autopilot.portfolio_budget import start_portfolio, plan_portfolio, reserve_start

START = "2026-12-03T18:00:00Z"
NOW = "2026-12-03T18:01:00Z"
SHA = "a"*40

def task(name, state="READY", **kw):
    return dict(dict(id=name, state=state, dependsOn=[], acceptance=["verified"],
                     evidence=["proof"] if state=="DONE" else []), **kw)

def project(repo, priority, *tasks):
    return dict(repository=repo, branch="main", priority=priority,
                checkpoint=dict(repository=repo, branch="main", head=SHA, tasks=list(tasks)))

class PortfolioBudgetTests(unittest.TestCase):
    def setUp(self):
        self.projects=[project("o/a",100,task("a")),project("o/b",20,task("b"))]
        self.estimates={"o/a#a":60,"o/b#b":30}
        self.heads={"o/a":SHA,"o/b":SHA}
    def start(self, **kw):
        return start_portfolio(self.projects,START,**dict(dict(minutes=5,max_starts=3,reserve_seconds=20),**kw))
    def plan(self,s,**kw):
        return plan_portfolio(s,self.projects,**dict(dict(observed_at=NOW,estimates=self.estimates,observed_heads=self.heads),**kw))
    def reserve(self,s,repo="o/a",task_id="a",**kw):
        return reserve_start(s,self.projects,expected_revision=s["revision"],repository=repo,task_id=task_id,
                             **dict(dict(observed_at=NOW,estimates=self.estimates,observed_heads=self.heads),**kw))
    def test_priority_and_nonmutation(self):
        s=self.start(); before=deepcopy(s)
        self.assertEqual(self.plan(s)["repository"],"o/a")
        self.assertEqual(s,before)
    def test_fit_skips_large_task(self):
        self.assertEqual(self.plan(self.start(),estimates={"o/a#a":300,"o/b#b":30})["repository"],"o/b")
    def test_project_estimate_must_fit_before_reservation(self):
        from autopilot.time_budget import start_budget
        self.projects[0]["checkpoint"]["timeBudget"] = start_budget(START, minutes=2)
        state = self.start()
        self.assertEqual(self.reserve(state)["reservations"][0]["estimatedSeconds"], 60)
        self.estimates["o/a#a"] = 61
        decision = self.plan(state)
        self.assertEqual(decision["excluded"]["o/a#a"], "PROJECT_TIME_FIT")
        self.assertEqual(decision["repository"], "o/b")
        with self.assertRaisesRegex(ValueError, "no longer admissible"):
            self.reserve(state)
        self.assertEqual(state["reservations"], [])

    def test_unknown_estimate_no_start(self):
        r=self.plan(self.start(),estimates={})
        self.assertEqual(r["action"],"ADMISSION_BLOCKED")
        self.assertEqual(r["excluded"]["o/a#a"],"ESTIMATE_MISSING")
    def test_project_cap(self):
        r=self.plan(self.start(project_caps={"o/a":0}))
        self.assertEqual(r["repository"],"o/b")
        self.assertEqual(r["excluded"]["o/a#a"],"PROJECT_LIMIT")
    def test_reservation_charges_start_without_completion(self):
        s=self.reserve(self.start())
        self.assertEqual(s["revision"],1)
        self.assertEqual(self.plan(s)["remainingStarts"],2)
        self.assertEqual(self.plan(s)["excluded"]["o/a#a"],"RESERVATION_UNRECONCILED")
    def test_planned_attempt_matches_reservation_after_recovery(self):
        self.projects[0]["checkpoint"]["tasks"][0]["attempts"] = 1
        state = self.start()
        self.assertEqual(self.plan(state)["attempt"], 2)
        reserved = self.reserve(state)
        self.assertEqual(reserved["reservations"][0]["attempt"], 2)
        self.assertEqual(state["reservations"], [])

    def test_no_replay_after_restart(self):
        s=self.reserve(self.start())
        with self.assertRaises(ValueError): self.reserve(s)
        self.assertEqual(self.plan(s)["repository"],"o/b")
    def test_hard_start_limit(self):
        s=self.reserve(self.start(max_starts=1))
        self.assertEqual(self.plan(s)["action"],"BATCH_END")
    def test_retry_charged_again_only_with_attempt_progress(self):
        s=self.reserve(self.start())
        self.projects[0]["checkpoint"]["tasks"][0]["attempts"]=1
        q=self.reserve(s,confirmed_absences=[("o/a#a",1)])
        self.assertEqual([x["attempt"] for x in q["reservations"]],[1,2])
    def test_unreconciled_reservation_blocks_other_task_on_branch(self):
        self.projects[0]["checkpoint"]["tasks"].append(task("second"))
        self.estimates["o/a#second"]=10
        s=self.reserve(self.start())
        r=self.plan(s)
        self.assertEqual(r["repository"],"o/b")
        self.assertEqual(r["excluded"]["o/a#second"],"BRANCH_RESERVATION_UNRECONCILED")
    def test_attempt_increment_alone_is_not_absence(self):
        s=self.reserve(self.start())
        self.projects[0]["checkpoint"]["tasks"][0]["attempts"]=1
        self.assertEqual(self.plan(s)["repository"],"o/b")
        with self.assertRaises(ValueError): self.reserve(s)
        self.assertEqual(self.plan(s,confirmed_absences=[("o/a#a",1)])["repository"],"o/a")
    def test_absence_requires_matching_reservation_and_checkpoint(self):
        s=self.reserve(self.start())
        for proof in ([("o/a#a",1)],[("o/b#b",1)],[("o/a#a",True)]):
            with self.subTest(proof=proof),self.assertRaises(ValueError):
                self.plan(s,confirmed_absences=proof)
    def test_stale_revision(self):
        s=self.reserve(self.start())
        with self.assertRaises(ValueError):
            reserve_start(s,self.projects,expected_revision=0,repository="o/b",task_id="b",
                          observed_at=NOW,estimates=self.estimates,observed_heads=self.heads)
    def test_time_end(self):
        self.assertEqual(self.plan(self.start(),observed_at="2026-12-03T18:05:00Z")["action"],"TIME_END")
    def test_drain(self):
        self.assertEqual(self.plan(self.start(),observed_at="2026-12-03T18:04:50Z")["action"],"TIME_DRAIN")
    def test_clock_missing_and_regressing(self):
        s=self.reserve(self.start())
        self.assertEqual(self.plan(s,observed_at=None)["action"],"OBSERVE_CLOCK")
        self.assertEqual(self.plan(s,observed_at=START)["action"],"CLOCK_REGRESSED")
    def test_recovery_precedes_admission(self):
        self.projects[0]["checkpoint"]["tasks"][0]["state"]="ACTIVE"
        r=self.plan(self.start(project_caps={"o/a":0}),estimates={})
        self.assertEqual(r["action"],"RECONCILE_ACTIVE")
    def test_verification_survives_start_limit(self):
        s=self.reserve(self.start(max_starts=1))
        self.projects[0]["checkpoint"]["tasks"][0]["state"]="VERIFY"
        self.assertEqual(self.plan(s)["action"],"VERIFY_REMOTE")
    def test_known_effect_not_filtered_by_budget(self):
        self.projects[0]["checkpoint"]["tasks"][0]["operationKey"]="known"
        r=self.plan(self.start(project_caps={"o/a":0}),confirmed_operations=["known"])
        self.assertEqual(r["action"],"VERIFY_EXISTING")
    def test_missing_head_prevents_mutation(self):
        self.assertEqual(self.plan(self.start(),observed_heads={})["action"],"OBSERVE_HEAD")
    def test_saved_portfolio_cannot_adopt_another_chat_session(self):
        for original, replacement in (("chat-a", "chat-b"), ("chat-a", None),
                                      (None, "chat-b")):
            with self.subTest(original=original, replacement=replacement):
                cp = self.projects[0]["checkpoint"]
                cp.pop("sessionId", None)
                if original is not None:
                    cp["sessionId"] = original
                state = self.start()
                self.assertEqual(self.plan(state)["repository"], "o/a")
                if replacement is None:
                    cp.pop("sessionId", None)
                else:
                    cp["sessionId"] = replacement
                with self.assertRaises(ValueError):
                    self.plan(state)

    def test_saved_scope_rejects_non_integer_priorities(self):
        for priority, invalid in ((1, True), (0, False), (100, 100.0), (1, 1.0)):
            with self.subTest(priority=priority, invalid=invalid):
                self.projects[0]["priority"] = priority
                saved = self.start()
                self.assertEqual(self.plan(saved)["state"]["scope"]["o/a"]["priority"], priority)
                saved["scope"]["o/a"]["priority"] = invalid
                with self.assertRaisesRegex(ValueError, "scope or priority"):
                    self.plan(saved)

    def test_scope_and_priority_pinned(self):
        s=self.start(); self.projects[0]["priority"]=99
        with self.assertRaises(ValueError): self.plan(s)
    def test_aging_rotates_after_bounded_wait(self):
        s=self.reserve(self.start(aging_per_turn=100))
        self.projects[0]["checkpoint"]["tasks"][0]["attempts"]=1
        before = deepcopy(self.projects)
        self.assertEqual(self.plan(s,confirmed_absences=[("o/a#a",1)])["repository"],"o/b")
        self.assertEqual(self.projects, before)
    def test_invalid_budget_values(self):
        for kw in (dict(max_starts=True),dict(project_caps={"o/x":1}),dict(aging_per_turn=-1),dict(reserve_seconds=-1)):
            with self.subTest(kw=kw),self.assertRaises(ValueError): self.start(**kw)
    def test_invalid_estimate(self):
        for estimates in ({"o/a#a":True},{"o/x#x":1},{"o/a#a":0}):
            with self.subTest(estimates=estimates),self.assertRaises(ValueError): self.plan(self.start(),estimates=estimates)
    def test_duplicate_ledger_rejected(self):
        s=self.reserve(self.start());s["reservations"].append(deepcopy(s["reservations"][0]));s["revision"]=2
        with self.assertRaises(ValueError): self.plan(s)
    def test_complete_even_with_no_estimates(self):
        self.projects=[project("o/a",100,task("a","DONE"))]
        self.assertEqual(self.plan(self.start(),estimates={},observed_heads={"o/a":SHA})["action"],"COMPLETE")

    def test_out_of_order_or_skipped_saved_reservations_rejected(self):
        for attempts in ((2, 1), (1, 3)):
            with self.subTest(attempts=attempts):
                s = self.start()
                s["reservations"] = [{"taskKey": "o/a#a", "attempt": n,
                                      "estimatedSeconds": 60} for n in attempts]
                s["revision"] = 2
                with self.assertRaisesRegex(ValueError, "Nonconsecutive"):
                    self.plan(s)

    def test_first_reservation_can_follow_preportfolio_attempt(self):
        self.projects[0]["checkpoint"]["tasks"][0]["attempts"] = 1
        s = self.reserve(self.start())
        self.assertEqual(s["reservations"][0]["attempt"], 2)

    def test_unrecorded_attempt_gap_blocks_entire_branch(self):
        self.projects[0]["checkpoint"]["tasks"].append(task("second"))
        self.estimates["o/a#second"] = 10
        s = self.reserve(self.start())
        self.projects[0]["checkpoint"]["tasks"][0]["attempts"] = 2
        r = self.plan(s, confirmed_absences=[("o/a#a", 1)])
        self.assertEqual(r["repository"], "o/b")
        self.assertEqual(r["excluded"]["o/a#a"], "RESERVATION_ATTEMPT_GAP")
        self.assertEqual(r["excluded"]["o/a#second"], "BRANCH_RESERVATION_UNRECONCILED")
        with self.assertRaises(ValueError):
            self.reserve(s, confirmed_absences=[("o/a#a", 1)])

    def test_absence_order_and_repetition_do_not_change_next_reservation(self):
        first = self.reserve(self.start())
        saved = self.reserve(first, repo="o/b", task_id="b")
        for project in self.projects:
            project["checkpoint"]["tasks"][0]["attempts"] = 1
        original = deepcopy(saved)
        a, b = ("o/a#a", 1), ("o/b#b", 1)
        expected = self.plan(saved, confirmed_absences=(a, b))
        self.assertEqual(expected["repository"], "o/a")
        expected_reserved = self.reserve(saved, confirmed_absences=(a, b))
        for proofs in ((b, a), [a, b, a, b], {a, b}, frozenset((a, b))):
            with self.subTest(proofs=proofs):
                self.assertEqual(self.plan(saved, confirmed_absences=proofs), expected)
                self.assertEqual(self.reserve(saved, confirmed_absences=proofs),
                                 expected_reserved)
        self.assertEqual(self.plan(saved, confirmed_absences=(b, b))["repository"], "o/b")
        self.assertEqual([(r["taskKey"], r["attempt"]) for r in expected_reserved["reservations"]],
                         [("o/a#a", 1), ("o/b#b", 1), ("o/a#a", 2)])
        self.assertEqual(saved, original)

    def test_valid_absence_does_not_mask_proof_for_an_unrecorded_attempt(self):
        saved = self.reserve(self.start())
        self.projects[0]["checkpoint"]["tasks"][0]["attempts"] = 1
        original = deepcopy(saved)
        correct, unknown = ("o/a#a", 1), ("o/a#a", 2)
        for claims in ((correct, unknown), (unknown, correct)):
            with self.subTest(claims=claims):
                with self.assertRaisesRegex(ValueError, "Unknown reservation absence"):
                    self.plan(saved, confirmed_absences=claims)
                with self.assertRaisesRegex(ValueError, "Unknown reservation absence"):
                    self.reserve(saved, confirmed_absences=claims)
                self.assertEqual(saved, original)
        result = self.reserve(saved, confirmed_absences=[correct])
        self.assertEqual([x["attempt"] for x in result["reservations"]], [1, 2])
        self.assertEqual(saved, original)

    def test_interleaved_task_reservations_preserve_per_task_order(self):
        s = self.reserve(self.start())
        s = self.reserve(s, repo="o/b", task_id="b")
        self.projects[0]["checkpoint"]["tasks"][0]["attempts"] = 1
        q = self.reserve(s, confirmed_absences=[("o/a#a", 1)])
        self.assertEqual([(x["taskKey"], x["attempt"]) for x in q["reservations"]],
                         [("o/a#a", 1), ("o/b#b", 1), ("o/a#a", 2)])

    def test_lagging_checkpoint_proof_is_not_the_same_as_no_proof_for_other_branch(self):
        saved = self.reserve(self.start())
        saved = self.reserve(saved, repo="o/b", task_id="b")
        self.projects[0]["checkpoint"]["tasks"][0]["attempts"] = 1
        original = deepcopy(saved)
        correct, lagging = ("o/a#a", 1), ("o/b#b", 1)
        for claims in ((correct, lagging), (lagging, correct)):
            with self.subTest(claims=claims):
                with self.assertRaisesRegex(ValueError, "Checkpoint does not reflect reconciled attempt"):
                    self.plan(saved, confirmed_absences=claims)
                with self.assertRaisesRegex(ValueError, "Checkpoint does not reflect reconciled attempt"):
                    self.reserve(saved, confirmed_absences=claims)
        decision = self.plan(saved, confirmed_absences=[correct])
        self.assertEqual((decision["repository"], decision["attempt"]), ("o/a", 2))
        self.assertEqual(decision["excluded"]["o/b#b"], "RESERVATION_UNRECONCILED")
        self.assertEqual(self.reserve(saved, confirmed_absences=[correct])["reservations"][-1]["attempt"], 2)
        self.assertEqual(saved, original)

    def test_confirmed_absence_cannot_restore_previous_project_time_fit(self):
        from autopilot.time_budget import start_budget, observe_budget
        cp = self.projects[0]["checkpoint"]
        cp["timeBudget"] = start_budget(START, minutes=2)
        saved = self.reserve(self.start())
        cp["tasks"][0]["attempts"] = 1
        proof = [("o/a#a", 1)]
        at_boundary = self.plan(saved, confirmed_absences=proof)
        self.assertEqual((at_boundary["repository"], at_boundary["attempt"]), ("o/a", 2))
        later = "2026-12-03T18:01:01Z"
        cp["timeBudget"] = observe_budget(cp["timeBudget"], later)["budget"]
        before = deepcopy((saved, self.projects))
        decision = self.plan(saved, observed_at=later, confirmed_absences=proof)
        self.assertEqual(decision["repository"], "o/b")
        self.assertEqual(decision["excluded"]["o/a#a"], "PROJECT_TIME_FIT")
        with self.assertRaisesRegex(ValueError, "Task no longer admissible"):
            self.reserve(saved, observed_at=later, confirmed_absences=proof)
        self.assertEqual((saved, self.projects), before)

    def test_project_clock_regression_does_not_restore_reconciled_retry(self):
        from autopilot.time_budget import start_budget, observe_budget
        cp = self.projects[0]["checkpoint"]
        cp["timeBudget"] = start_budget(START, minutes=2)
        saved = self.reserve(self.start())
        cp["tasks"][0]["attempts"] = 1
        proof = [("o/a#a", 1)]
        later = "2026-12-03T18:01:01Z"
        cp["timeBudget"] = observe_budget(cp["timeBudget"], later)["budget"]
        prior = deepcopy((saved, self.projects))
        # NOW remains admissible for the portfolio clock, but is stale for A.
        result = self.plan(saved, observed_at=NOW, confirmed_absences=proof)
        self.assertEqual(result["time"]["state"], "RUNNING")
        self.assertEqual(result["excluded"]["o/a#a"], "PROJECT_TIME_FIT")
        self.assertEqual((result["action"], result["repository"]), ("EXECUTE", "o/b"))
        with self.assertRaisesRegex(ValueError, "Task no longer admissible"):
            self.reserve(saved, observed_at=NOW, confirmed_absences=proof)
        self.assertEqual((saved, self.projects), prior)
