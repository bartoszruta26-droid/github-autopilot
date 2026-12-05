"""Bounded CI waiting against an injected executor and deterministic clock."""
import unittest
from datetime import datetime, timedelta, timezone
from autopilot.time_budget import start_budget

SHA="a"*40
TREE="b"*40
START="2026-12-05T07:40:00+01:00"


class Clock:
    def __init__(self):
        self.now=datetime.fromisoformat(START)
        self.delays=[]
    def stamp(self):
        return self.now.isoformat()
    def sleep(self, seconds):
        self.delays.append(seconds)
        self.now+=timedelta(seconds=seconds)


def observation(status="completed", conclusion="success"):
    run={"id":101,"workflow_id":11,"head_sha":SHA,"run_attempt":1,
         "status":status,"conclusion":conclusion,"updated_at":START}
    job={"id":201,"name":"unit","run_id":101,"head_sha":SHA,
         "run_attempt":1,"status":status,"conclusion":conclusion}
    return {11:{"run":run,"runAfter":dict(run),"jobs":[job],"jobsComplete":True}}


class WaitTests(unittest.TestCase):
    def execute(self, rows, **kw):
        from autopilot.ci_wait import wait_for_ci
        clock=Clock()
        saved=[]
        iterator=iter(rows)
        args=dict(expected_head=SHA,expected_tree=TREE,requirements={11:["unit"]},
                  budget=start_budget(START,minutes=32),
                  observe=lambda timeout: next(iterator),
                  read_ref=lambda timeout:(SHA,TREE),clock=clock.stamp,
                  sleep=clock.sleep,persist=lambda state:saved.append(state))
        args.update(kw)
        return wait_for_ci(**args),clock,saved

    def test_wait_and_resume_after_verified_success(self):
        result,clock,saved=self.execute([{},observation("queued",None),
                                          observation("in_progress",None),observation()])
        self.assertEqual(result["state"],"CI_PASS")
        self.assertEqual(result["nextAction"],"VERIFY_ACCEPTANCE")
        self.assertEqual(clock.delays,[15,30,60])
        self.assertEqual(result["checks"],4)
        self.assertEqual(saved[-1],result)

    def test_no_timer_preserves_pending_state(self):
        result,clock,saved=self.execute([{}],sleep=None)
        self.assertEqual(result["state"],"PENDING_CI")
        self.assertEqual(result["reason"],"TIMER_UNAVAILABLE")
        self.assertEqual(clock.delays,[])
        self.assertEqual(saved[-1],result)

    def test_changed_ref_is_never_pass(self):
        result,_,_=self.execute([observation()],read_ref=lambda timeout:("c"*40,TREE))
        self.assertEqual(result["state"],"STALE")

    def test_failure_goes_to_log_inspection(self):
        result,clock,_=self.execute([observation(conclusion="failure")])
        self.assertEqual(result["state"],"CI_FAIL")
        self.assertEqual(result["nextAction"],"INSPECT_LOGS")
        self.assertEqual(clock.delays,[])

    def test_budget_does_not_restart_or_sleep_past_deadline(self):
        result,clock,_=self.execute([{}]*10,budget=start_budget(START,minutes=1),reserve_seconds=10)
        self.assertEqual(result["state"],"PENDING_CI")
        self.assertLessEqual(sum(clock.delays),50)
        self.assertEqual(result["budget"]["deadlineAt"],"2026-12-05T06:41:00+00:00")

    def test_required_jobs_and_stable_snapshot_are_mandatory(self):
        obs=observation()
        del obs[11]["runAfter"]
        result,_,_=self.execute([obs],max_checks=1)
        self.assertEqual(result["state"],"PENDING_CI")


    def test_resume_preserves_next_check_and_original_deadline(self):
        from autopilot.ci_wait import wait_for_ci
        initial,_,_=self.execute([{}],sleep=None)
        result,clock,saved=self.execute([observation()],resume=initial)
        self.assertEqual(result["state"],"CI_PASS")
        self.assertEqual(clock.delays,[15])
        self.assertEqual(result["checks"],2)
        self.assertEqual(result["budget"]["deadlineAt"],initial["budget"]["deadlineAt"])

    def test_retry_after_is_respected(self):
        from autopilot.ci_wait import RetryAfter
        calls=[]
        def read(timeout):
            calls.append(timeout)
            if len(calls)==1:
                raise RetryAfter(45)
            return observation()
        result,clock,_=self.execute([],observe=read)
        self.assertEqual(result["state"],"CI_PASS")
        self.assertEqual(clock.delays,[45])

    def test_invalid_remote_evidence_retains_checkpoint(self):
        result,_,saved=self.execute([{"unknown":{}}])
        self.assertEqual(result["state"],"PENDING_CI")
        self.assertEqual(result["reason"],"INVALID_OBSERVATION")
        self.assertEqual(saved[-1],result)

    def test_timer_that_returns_early_never_spins(self):
        result,_,_=self.execute([{}],sleep=lambda seconds:None)
        self.assertEqual(result["reason"],"TIMER_INCOMPLETE")
        self.assertEqual(result["checks"],1)

    def test_resume_cannot_change_deadline(self):
        initial,_,_=self.execute([{}],sleep=None)
        with self.assertRaises(ValueError):
            self.execute([observation()],resume=initial,budget=start_budget(START,minutes=33))
