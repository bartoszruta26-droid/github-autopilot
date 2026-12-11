"""Timed runs use actual clock observations and preserve the original deadline."""
import unittest
from autopilot.time_budget import start_budget, observe_budget, validate_budget
from autopilot.continuity import decide_run
from autopilot.checkpoint import validate_checkpoint

START="2026-12-03T18:00:00+01:00"
SHA="a"*40
def task(key,state="READY"):
    return dict(id=key,state=state,dependsOn=[],acceptance=["test"],evidence=["verified"] if state=="DONE" else [])
def cp(*tasks,**kw):
    return dict(repository="o/r",branch="dev",head=SHA,tasks=list(tasks),**kw)

class TimeBudgetTests(unittest.TestCase):
    def setUp(self):
        self.b=start_budget(START,minutes=5)
    def test_deadline_normalized_to_utc(self):
        self.assertEqual(self.b["deadlineAt"],"2026-12-03T17:05:00+00:00")
    def test_actual_elapsed_not_task_count(self):
        p=observe_budget(self.b,"2026-12-03T17:02:00Z")
        self.assertEqual((p["state"],p["elapsedSeconds"],p["remainingSeconds"]),("RUNNING",120,180))
    def test_exact_deadline(self):
        self.assertEqual(observe_budget(self.b,"2026-12-03T17:05:00Z")["state"],"TIME_END")
    def test_after_deadline(self):
        p=observe_budget(self.b,"2026-12-03T17:07:00Z")
        self.assertEqual((p["remainingSeconds"],p["overrunSeconds"]),(0,120))
    def test_missing_clock(self):
        self.assertEqual(observe_budget(self.b,None)["state"],"OBSERVE_CLOCK")
    def test_naive_clock_rejected(self):
        with self.assertRaises(ValueError):
            observe_budget(self.b,"2026-12-03T17:01:00")
    def test_clock_regression_does_not_extend(self):
        p=observe_budget(self.b,"2026-12-03T17:03:00Z")
        q=observe_budget(p["budget"],"2026-12-03T17:02:59Z")
        self.assertEqual(q["state"],"CLOCK_REGRESSED")
        self.assertEqual(q["budget"],p["budget"])
    def test_resume_retains_original_deadline(self):
        p=observe_budget(self.b,"2026-12-03T17:03:00Z")
        q=observe_budget(p["budget"],"2026-12-03T17:04:30Z")
        self.assertEqual(q["remainingSeconds"],30)
        self.assertEqual(q["budget"]["deadlineAt"],self.b["deadlineAt"])
    def test_duration_across_midnight_and_offset_change(self):
        p=start_budget("2026-10-25T02:58:00+02:00",minutes=5)
        self.assertEqual(observe_budget(p,"2026-10-25T02:03:00+01:00")["state"],"TIME_END")
    def test_until_absolute_deadline(self):
        p=start_budget(START,until="2026-12-03T18:08:00+01:00")
        self.assertEqual(observe_budget(p,START)["remainingSeconds"],480)
    def test_invalid_budget_spec(self):
        for kw in (dict(minutes=True),dict(minutes=0),dict(minutes=1441),dict(minutes=5,until=START),dict(until=START),{}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                start_budget(START,**kw)
    def test_no_mutation(self):
        p=observe_budget(self.b,"2026-12-03T17:01:00Z")
        self.assertNotEqual(p["budget"]["lastObservedAt"],self.b["lastObservedAt"])
    def test_invalid_saved_state(self):
        with self.assertRaises(ValueError):
            validate_budget({**self.b,"deadlineAt":START})
    def test_checkpoint_retains_budget(self):
        self.assertTrue(validate_checkpoint(cp(task("a"),timeBudget=self.b)))
        with self.assertRaises(ValueError):
            validate_checkpoint(cp(task("a"),timeBudget={}))
    def test_optional_reserve(self):
        p=observe_budget(self.b,"2026-12-03T17:04:50Z",reserve_seconds=15)
        self.assertEqual(p["state"],"DRAIN")
        self.assertEqual(p["remainingSeconds"],10)

class TimedContinuityTests(unittest.TestCase):
    def setUp(self):
        self.b=start_budget(START,minutes=5)
    def pick(self,*tasks,at="2026-12-03T17:01:00Z",**kw):
        return decide_run(cp(*tasks,timeBudget=self.b),observed_head=SHA,observed_at=at,**kw)
    def test_time_mode_continues_after_target(self):
        p=self.pick(task("a","DONE"),task("b"),target=1,verified_ids=["a"])
        self.assertEqual(p["action"],"EXECUTE")
        self.assertTrue(p["targetReached"])
    def test_expired_time_stops_new_mutation(self):
        p=self.pick(task("a"),at="2026-12-03T17:05:00Z")
        self.assertEqual((p["action"],p["terminal"]),("TIME_END",True))
    def test_expired_active_preserved_for_resume(self):
        self.assertEqual(self.pick(task("a","ACTIVE"),at="2026-12-03T17:06:00Z")["action"],"TIME_END")
    def test_missing_clock_no_new_work(self):
        self.assertEqual(self.pick(task("a"),at=None)["action"],"OBSERVE_CLOCK")
    def test_explicit_hard_limit_also_applies(self):
        self.assertEqual(self.pick(task("a","DONE"),task("b"),verified_ids=["a"],hard_limit=1)["action"],"BATCH_END")
    def test_all_done_early(self):
        self.assertEqual(self.pick(task("a","DONE"),scope_exhausted=True)["action"],"COMPLETE")
    def test_reserve_does_not_start_new_work(self):
        self.assertEqual(self.pick(task("a"),at="2026-12-03T17:04:50Z",reserve_seconds=15)["action"],"TIME_DRAIN")
    def test_reserve_permits_readback(self):
        self.assertEqual(self.pick(task("a","VERIFY"),at="2026-12-03T17:04:50Z",reserve_seconds=15)["action"],"VERIFY_REMOTE")
    def test_user_stop_precedence(self):
        self.assertEqual(self.pick(task("a"),at=None,stop_reason="USER_STOP",stop_evidence="user asked")["action"],"USER_STOP")


class DefaultCommandBudgetTests(unittest.TestCase):
    def test_default_counts_from_receipt_not_initialization(self):
        from autopilot.time_budget import command_budget
        r=command_budget("2026-12-04T22:26:00Z",command_started_at="2026-12-04T23:21:22+01:00")
        self.assertEqual(r["budget"]["deadlineAt"],"2026-12-04T23:06:22+00:00")
        self.assertEqual((r["startSource"],r["elapsedSeconds"],r["remainingSeconds"]),
                         ("COMMAND_RECEIPT",278,2422))

    def test_proxy_and_explicit_duration_and_deadline(self):
        from autopilot.time_budget import command_budget
        r=command_budget(START)
        self.assertEqual((r["startSource"],r["remainingSeconds"]),("FIRST_OBSERVATION",2700))
        self.assertEqual(command_budget(START,minutes=7)["remainingSeconds"],420)
        self.assertEqual(command_budget(START,until="2026-12-03T18:12:00+01:00")["remainingSeconds"],720)

    def test_resume_never_resets(self):
        from autopilot.time_budget import command_budget
        b=command_budget(START)["budget"]
        r=command_budget("2026-12-03T17:44:59Z",saved_budget=b)
        self.assertEqual(r["remainingSeconds"],1)
        self.assertEqual(r["budget"]["deadlineAt"],b["deadlineAt"])
        self.assertEqual(command_budget("2026-12-03T17:45:00Z",saved_budget=r["budget"])["state"],"TIME_END")
        for kw in (dict(minutes=32),dict(count_only=True),dict(command_started_at="2026-12-03T17:01:00Z")):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                command_budget(START,saved_budget=b,**kw)

    def test_missing_and_regressing_clock(self):
        from autopilot.time_budget import command_budget
        self.assertIsNone(command_budget(None)["budget"])
        self.assertEqual(command_budget(None,command_started_at=START)["state"],"OBSERVE_CLOCK")
        self.assertEqual(command_budget("2026-12-03T16:59:59Z",command_started_at=START)["state"],"CLOCK_REGRESSED")

    def test_invalid_time_options_are_rejected_even_without_a_clock(self):
        from autopilot.time_budget import command_budget
        for kwargs in ({"minutes": 0}, {"minutes": True}, {"minutes": 1441},
                       {"until": "2026-12-03T17:09:00"}, {"until": "not-a-date"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                command_budget(None, **kwargs)
        for kwargs in ({"minutes": 5}, {"until": "2026-12-03T17:09:00Z"}):
            with self.subTest(kwargs=kwargs):
                pending = command_budget(None, **kwargs)
                self.assertEqual(pending["state"], "OBSERVE_CLOCK")
                self.assertIsNone(pending["budget"])

    def test_count_only_is_explicit(self):
        from autopilot.time_budget import command_budget
        self.assertEqual(command_budget(None,count_only=True)["state"],"COUNT")
        with self.assertRaises(ValueError): command_budget(START,count_only=True,minutes=1)
        with self.assertRaises(ValueError): command_budget(START,count_only=1)

    def test_commit_window_clamps_to_session_and_reserve(self):
        from autopilot.time_budget import command_budget,commit_admission
        b=command_budget(START)["budget"]
        self.assertEqual(commit_admission(b,START)["timeoutSeconds"],480)
        late="2026-12-03T17:43:00Z"
        self.assertEqual(commit_admission(b,late,reserve_seconds=30)["timeoutSeconds"],90)
        self.assertFalse(commit_admission(b,late,estimated_seconds=91,reserve_seconds=30)["admit"])
        for at in (None,"2026-12-03T17:45:00Z","2026-12-03T16:59:59Z"):
            self.assertFalse(commit_admission(b,at)["admit"])
        self.assertFalse(commit_admission(b,"2026-12-03T17:44:59.500000Z")["admit"])


class CalendarBudgetBoundaryTests(unittest.TestCase):
    def test_long_expired_budget_preserves_fractional_second_rounding(self):
        budget = start_budget("1900-01-01T00:00:00Z", minutes=1)
        # 219146 days separate the two calendar dates.
        elapsed = 219146 * 86400
        for fraction in ("000001", "999999"):
            with self.subTest(fraction=fraction):
                result = observe_budget(budget, f"2500-01-01T00:00:00.{fraction}Z")
                self.assertEqual(result["elapsedSeconds"], elapsed)
                self.assertEqual(result["overrunSeconds"], elapsed - 60 + 1)

    def test_unrepresentable_deadline_is_a_validation_error(self):
        from autopilot.time_budget import command_budget
        start="9999-12-31T23:59:30Z"
        for create in (lambda: start_budget(start,minutes=1),
                       lambda: command_budget(start)):
            with self.subTest(create=create),self.assertRaisesRegex(ValueError,"deadline"):
                create()

    def test_representable_deadline_is_not_shortened_or_reset(self):
        from autopilot.time_budget import command_budget
        start="9999-12-31T23:58:59.999999Z"
        budget=start_budget(start,minutes=1)
        self.assertEqual(budget["deadlineAt"],"9999-12-31T23:59:59.999999+00:00")
        resumed=command_budget("9999-12-31T23:59:59.999999Z",saved_budget=budget)
        self.assertEqual(resumed["state"],"TIME_END")
        self.assertEqual(resumed["budget"]["deadlineAt"],budget["deadlineAt"])
