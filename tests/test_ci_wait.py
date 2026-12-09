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


    def test_intermediate_persistence_copies_only_once_and_result_is_isolated(self):
        from copy import deepcopy
        from unittest.mock import patch
        copies = []

        def observed_copy(value):
            if isinstance(value, dict) and value.get("schema") == "CI-WAIT-1":
                copies.append(value["reason"])
            return deepcopy(value)

        with patch("autopilot.ci_wait.deepcopy", side_effect=observed_copy):
            result, _, saved = self.execute([{}, observation()])

        causes = ["OBSERVATION_PENDING", "RUN_PENDING", "PAUSE",
                  "OBSERVATION_PENDING", "ALL_REQUIRED_PASSED"]
        self.assertEqual([x["reason"] for x in saved], causes)
        self.assertEqual(copies, causes + ["ALL_REQUIRED_PASSED"])
        self.assertEqual(result["state"], "CI_PASS")
        self.assertEqual(saved[-1], result)
        saved[-1]["workflows"].clear()
        self.assertEqual(len(result["workflows"]), 1)

    def test_mismatch_from_ref_read_after_deadline_is_not_a_fresh_result(self):
        for slow_step, expected_observations in ((1, 0), (2, 1)):
            with self.subTest(slow_step=slow_step):
                clock, refs, observations = Clock(), [], []
                budget = start_budget(START, minutes=1)

                def ref(timeout):
                    refs.append(timeout)
                    if len(refs) == slow_step:
                        clock.now += timedelta(seconds=60)
                        return ("c" * 40, TREE)
                    return (SHA, TREE)

                def observe(timeout):
                    observations.append(timeout)
                    return observation()

                result, _, saved = self.execute(
                    [], read_ref=ref, observe=observe, clock=clock.stamp,
                    sleep=clock.sleep, budget=budget,
                )
                self.assertEqual((result["state"], result["reason"]),
                                 ("PENDING_CI", "TIME_END"))
                self.assertEqual(result["budget"]["deadlineAt"], budget["deadlineAt"])
                self.assertEqual(datetime.fromisoformat(result["budget"]["lastObservedAt"]), clock.now)
                self.assertEqual(len(refs), slow_step)
                self.assertEqual(len(observations), expected_observations)
                self.assertEqual(saved[-1], result)
                self.assertEqual(clock.delays, [])

    def test_resume_keeps_observed_deadline_when_clock_is_missing_or_regresses(self):
        clock = Clock()
        budget = start_budget(START, minutes=1)

        def finish_after_deadline(_timeout):
            clock.now += timedelta(seconds=62)
            return observation()

        expired, _, _ = self.execute(
            [], budget=budget, clock=clock.stamp, observe=finish_after_deadline,
        )
        self.assertEqual(expired["reason"], "TIME_END")
        self.assertEqual(datetime.fromisoformat(expired["budget"]["lastObservedAt"]), clock.now)

        for next_read in (None, START, "unparseable"):
            with self.subTest(next_read=next_read):
                clock_calls = []
                side_effects = []

                def stamp():
                    clock_calls.append(True)
                    return next_read

                def operation(*args):
                    side_effects.append(args)
                    self.fail("Expired checkpoint cannot start another observation")

                result, _, saved = self.execute(
                    [], budget=budget, resume=expired, clock=stamp,
                    observe=operation, read_ref=operation, sleep=operation, on_wait=operation,
                )
                self.assertEqual((result["state"], result["reason"]),
                                 ("PENDING_CI", "TIME_END"))
                self.assertEqual(result["budget"], expired["budget"])
                self.assertEqual(result["checks"], expired["checks"])
                self.assertEqual(result["workflows"], expired["workflows"])
                self.assertEqual(saved, [result])
                self.assertFalse(clock_calls or side_effects)

    def test_wait_intent_uses_clock_after_persisting_pause(self):
        for write_seconds, expected_delay in ((4, 11), (20, 0)):
            with self.subTest(write_seconds=write_seconds):
                clock, events = Clock(), []

                def persist(state):
                    if state["reason"] == "PAUSE":
                        clock.now += timedelta(seconds=write_seconds)

                result, _, _ = self.execute(
                    [observation("in_progress", None), observation()],
                    clock=clock.stamp, sleep=clock.sleep, persist=persist,
                    on_wait=events.append,
                )
                self.assertEqual(result["state"], "CI_PASS")
                self.assertEqual(result["checks"], 2)
                self.assertEqual(sum(clock.delays), expected_delay)
                if expected_delay:
                    first = events[0]
                    self.assertEqual(first["status"], "WAIT_INTENT")
                    self.assertEqual(first["delaySeconds"], expected_delay)
                    self.assertEqual(datetime.fromisoformat(first["observedAt"]),
                                     datetime.fromisoformat(START) + timedelta(seconds=write_seconds))
                    self.assertEqual(events[-1]["status"], "WAIT_FINISHED")
                else:
                    self.assertEqual(events, [])

    def test_slow_pause_checkpoint_cannot_report_wait_after_deadline(self):
        clock, events, calls = Clock(), [], []
        budget = start_budget(START, minutes=1)

        def observe(timeout):
            calls.append(timeout)
            return observation("in_progress", None)

        def persist(state):
            if state["reason"] == "PAUSE":
                clock.now += timedelta(seconds=60)

        result, _, _ = self.execute(
            [], observe=observe, clock=clock.stamp, sleep=clock.sleep,
            persist=persist, on_wait=events.append, budget=budget,
        )
        self.assertEqual((result["state"], result["reason"]), ("PENDING_CI", "TIME_END"))
        self.assertEqual(result["budget"]["deadlineAt"], budget["deadlineAt"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(result["checks"], 1)
        self.assertEqual(events, [])
        self.assertEqual(clock.delays, [])


    def test_wait_report_or_timer_failure_after_deadline_records_fresh_budget(self):
        for fail_at in ("WAIT_INTENT", "WAITING", "WAIT_FINISHED", "timer"):
            with self.subTest(fail_at=fail_at):
                clock, observations, events = Clock(), [], []
                budget = start_budget(START, minutes=1)

                def pending_run(timeout):
                    observations.append(timeout)
                    return {}

                def fail_callback():
                    clock.now += timedelta(seconds=60)
                    raise OSError("local wait callback failed")

                def report(event):
                    events.append(event["status"])
                    if event["status"] == fail_at:
                        fail_callback()

                def sleep(seconds):
                    if fail_at == "timer":
                        fail_callback()
                    clock.sleep(seconds)

                done, _, saved = self.execute(
                    [], observe=pending_run, on_wait=report, sleep=sleep,
                    clock=clock.stamp, budget=budget,
                )
                self.assertEqual((done["state"], done["reason"]),
                                 ("PENDING_CI", "TIME_END"))
                self.assertEqual(done["budget"]["deadlineAt"], budget["deadlineAt"])
                self.assertEqual(datetime.fromisoformat(done["budget"]["lastObservedAt"]), clock.now)
                self.assertEqual(datetime.fromisoformat(done["nextCheckAt"]),
                                 datetime.fromisoformat(START) + timedelta(seconds=15))
                self.assertEqual(done["checks"], len(observations))
                self.assertEqual(len(observations), 1)
                self.assertEqual(saved[-1], done)

    def test_wait_reporting_failure_keeps_provider_checkpoint_pending(self):
        from autopilot.ci_wait import RetryAfter

        clock = Clock()
        calls = []

        def limited(timeout):
            calls.append(timeout)
            raise RetryAfter(95)

        def unavailable(event):
            self.assertEqual(event["status"], "WAIT_INTENT")
            raise OSError("telemetry disconnected")

        stopped, _, saved = self.execute([], observe=limited, clock=clock.stamp,
                                         sleep=clock.sleep, on_wait=unavailable)
        self.assertEqual((stopped["state"], stopped["reason"]),
                         ("PENDING_CI", "WAIT_REPORT_FAILED"))
        self.assertEqual(datetime.fromisoformat(stopped["nextCheckAt"]),
                         datetime.fromisoformat(START) + timedelta(seconds=95))
        self.assertEqual(stopped["checks"], 1)
        self.assertEqual(stopped["consecutiveObservationFailures"], 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(clock.delays, [])
        self.assertEqual(saved[-1], stopped)

        resumed, _, _ = self.execute([observation()], clock=clock.stamp,
                                     sleep=clock.sleep, resume=stopped)
        self.assertEqual(resumed["state"], "CI_PASS")
        self.assertEqual(resumed["budget"]["deadlineAt"], stopped["budget"]["deadlineAt"])
        self.assertEqual(clock.delays, [95])

    def test_unserializable_wait_event_leaves_the_same_provider_hold(self):
        from autopilot.ci_wait import RetryAfter

        for phase, elapsed, delays in (
            ("WAIT_INTENT", 3, []),
            ("WAITING", 13, [10]),
            ("WAIT_FINISHED", 28, [10, 10, 5]),
        ):
            with self.subTest(phase=phase):
                clock, observations, events = Clock(), [], []

                def observe(timeout):
                    observations.append(timeout)
                    raise RetryAfter(25)

                def reject_event(event):
                    events.append(event["status"])
                    if event["status"] == phase:
                        clock.now += timedelta(seconds=3)
                        raise ValueError("the report payload could not be serialized")

                stopped, _, saved = self.execute(
                    [], observe=observe, clock=clock.stamp,
                    sleep=clock.sleep, on_wait=reject_event,
                )
                self.assertEqual((stopped["state"], stopped["reason"]),
                                 ("PENDING_CI", "WAIT_REPORT_FAILED"))
                baseline = datetime.fromisoformat(START)
                self.assertEqual(datetime.fromisoformat(stopped["nextCheckAt"]),
                                 baseline + timedelta(seconds=25))
                self.assertEqual(datetime.fromisoformat(stopped["budget"]["lastObservedAt"]),
                                 baseline + timedelta(seconds=elapsed))
                self.assertEqual(stopped["checks"], len(observations))
                self.assertEqual(len(observations), 1)
                self.assertEqual(stopped["consecutiveObservationFailures"], 0)
                self.assertEqual(clock.delays, delays)
                self.assertEqual(events[-1], phase)
                self.assertEqual(saved[-1], stopped)

    def test_unimplemented_wait_reporter_preserves_hold_and_observed_time(self):
        from autopilot.ci_wait import RetryAfter

        for elapsed, reason in ((3, "WAIT_REPORT_FAILED"), (60, "TIME_END")):
            with self.subTest(elapsed=elapsed):
                clock, observations, events = Clock(), [], []
                budget = start_budget(START, minutes=1)

                def limited(timeout):
                    observations.append(timeout)
                    raise RetryAfter(35)

                def unavailable(event):
                    events.append(event)
                    clock.now += timedelta(seconds=elapsed)
                    raise NotImplementedError("host does not expose wait telemetry")

                stopped, _, saved = self.execute(
                    [], observe=limited, clock=clock.stamp, sleep=clock.sleep,
                    on_wait=unavailable, budget=budget,
                )
                self.assertEqual((stopped["state"], stopped["reason"]),
                                 ("PENDING_CI", reason))
                self.assertEqual(stopped["budget"]["deadlineAt"], budget["deadlineAt"])
                self.assertEqual(datetime.fromisoformat(stopped["budget"]["lastObservedAt"]), clock.now)
                self.assertEqual(datetime.fromisoformat(stopped["nextCheckAt"]),
                                 datetime.fromisoformat(START) + timedelta(seconds=35))
                self.assertEqual([event["status"] for event in events], ["WAIT_INTENT"])
                self.assertEqual(stopped["checks"], len(observations))
                self.assertEqual(len(observations), 1)
                self.assertEqual(stopped["consecutiveObservationFailures"], 0)
                self.assertEqual(clock.delays, [])
                self.assertEqual(saved[-1], stopped)

    def test_timer_transport_failure_preserves_next_check_and_provider_hold(self):
        from autopilot.ci_wait import RetryAfter

        clock = Clock()
        observations = []
        events = []

        def limited(timeout):
            observations.append(timeout)
            raise RetryAfter(95)

        def unavailable(seconds):
            clock.sleep(2)  # The host can fail after part of the wait.
            raise OSError("timer disconnected")

        stopped, _, saved = self.execute([], observe=limited, clock=clock.stamp,
                                         sleep=unavailable, on_wait=events.append)
        self.assertEqual((stopped["state"], stopped["reason"]),
                         ("PENDING_CI", "TIMER_FAILED"))
        self.assertEqual(datetime.fromisoformat(stopped["nextCheckAt"]),
                         datetime.fromisoformat(START) + timedelta(seconds=95))
        self.assertEqual(stopped["checks"], 1)
        self.assertEqual(stopped["consecutiveObservationFailures"], 0)
        self.assertEqual(len(observations), 1)
        self.assertEqual([x["status"] for x in events], ["WAIT_INTENT"])
        self.assertEqual(saved[-1], stopped)

        resumed, _, _ = self.execute([observation()], clock=clock.stamp,
                                     sleep=clock.sleep, resume=stopped)
        self.assertEqual(resumed["state"], "CI_PASS")
        self.assertEqual(resumed["checks"], 2)
        self.assertEqual(resumed["budget"]["deadlineAt"], stopped["budget"]["deadlineAt"])
        self.assertEqual(clock.delays, [2, 93])

    def test_host_timer_rejection_preserves_confirmed_hold_and_resume(self):
        from autopilot.ci_wait import RetryAfter

        clock = Clock()
        observations, events = [], []

        def limited(timeout):
            observations.append(timeout)
            raise RetryAfter(95)

        def rejected(seconds):
            clock.sleep(2)
            raise ValueError("host timer rejected the delay")

        stopped, _, saved = self.execute([], observe=limited, clock=clock.stamp,
                                         sleep=rejected, on_wait=events.append)
        self.assertEqual((stopped["state"], stopped["reason"]),
                         ("PENDING_CI", "TIMER_FAILED"))
        self.assertEqual(datetime.fromisoformat(stopped["nextCheckAt"]),
                         datetime.fromisoformat(START) + timedelta(seconds=95))
        self.assertEqual(datetime.fromisoformat(stopped["budget"]["lastObservedAt"]), clock.now)
        self.assertEqual(stopped["consecutiveObservationFailures"], 0)
        self.assertEqual(len(observations), 1)
        self.assertEqual([x["status"] for x in events], ["WAIT_INTENT"])
        self.assertEqual(saved[-1], stopped)

        resumed, _, _ = self.execute([observation()], clock=clock.stamp,
                                     sleep=clock.sleep, resume=stopped)
        self.assertEqual(resumed["state"], "CI_PASS")
        self.assertEqual(resumed["budget"]["deadlineAt"], stopped["budget"]["deadlineAt"])
        self.assertEqual(clock.delays, [2, 93])

    def test_wait_and_resume_after_verified_success(self):
        result,clock,saved=self.execute([{},observation("queued",None),
                                          observation("in_progress",None),observation()])
        self.assertEqual(result["state"],"CI_PASS")
        self.assertEqual(result["nextAction"],"VERIFY_ACCEPTANCE")
        self.assertEqual(clock.delays,[15,30,60])
        self.assertEqual(result["checks"],4)
        self.assertEqual(saved[-1],result)

    def test_wait_horizon_keeps_a_representable_deadline_at_calendar_end(self):
        clock = Clock()
        clock.now = datetime(9999, 12, 31, 23, 57, tzinfo=timezone.utc)
        budget = start_budget(clock.stamp(), until="9999-12-31T23:59:00Z")
        result, _, saved = self.execute([observation()], clock=clock.stamp,
                                        sleep=clock.sleep, budget=budget)
        self.assertEqual(result["state"], "CI_PASS")
        self.assertEqual(result["budget"]["deadlineAt"], budget["deadlineAt"])
        self.assertEqual(result["checks"], 1)
        self.assertEqual(clock.delays, [])
        self.assertEqual(saved[-1], result)

    def test_unrepresentable_retry_after_remains_pending_across_resume(self):
        from autopilot.ci_wait import RetryAfter

        clock = Clock()
        clock.now = datetime(9999, 12, 31, 23, 57, tzinfo=timezone.utc)
        budget = start_budget(clock.stamp(), until="9999-12-31T23:59:00Z")

        def rate_limited(_timeout):
            raise RetryAfter(86400)

        initial, _, saved = self.execute([], observe=rate_limited, clock=clock.stamp,
                                         sleep=clock.sleep, budget=budget)
        self.assertEqual((initial["state"], initial["reason"]),
                         ("PENDING_CI", "RETRY_AFTER_OUTSIDE_CALENDAR"))
        self.assertEqual(initial["pendingRetryAfterSeconds"], 86400)
        self.assertIsNone(initial["nextCheckAt"])
        self.assertEqual(initial["budget"]["deadlineAt"], budget["deadlineAt"])
        self.assertEqual(saved[-1], initial)

        def unexpected(_timeout):
            self.fail("provider must not be checked before its embargo")

        resumed, _, _ = self.execute([], observe=unexpected, clock=clock.stamp, resume=initial,
                                       sleep=clock.sleep, budget=budget)
        self.assertEqual(resumed, initial)
        self.assertEqual(clock.delays, [])

    def test_unrepresentable_ordinary_check_respects_remaining_budget(self):
        clock = Clock()
        clock.now = datetime(9999, 12, 31, 23, 59, 54, tzinfo=timezone.utc)
        budget = start_budget(clock.stamp(), until="9999-12-31T23:59:59Z")
        result, _, _ = self.execute([{}], clock=clock.stamp, sleep=clock.sleep,
                                     budget=budget, reserve_seconds=0)
        self.assertEqual(result["reason"], "INSUFFICIENT_WAIT_BUDGET")
        self.assertIsNone(result["nextCheckAt"])
        self.assertEqual(clock.delays, [])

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

    def test_rate_limit_survives_missing_clock_and_resume(self):
        from autopilot.ci_wait import RetryAfter
        clock=Clock()
        missing=[False]
        calls=[]
        def stamp():
            return None if missing[0] else clock.stamp()
        def read(timeout):
            calls.append(clock.stamp())
            missing[0]=True
            raise RetryAfter(45)
        initial,_,_=self.execute([],clock=stamp,sleep=clock.sleep,observe=read)
        self.assertEqual(initial["state"],"PENDING_CI")
        self.assertEqual(initial["reason"],"OBSERVE_CLOCK")
        self.assertEqual(initial["pendingRetryAfterSeconds"],45)
        self.assertIsNone(initial["nextCheckAt"])
        self.assertEqual(len(calls),1)
        missing[0]=False
        clock.now+=timedelta(seconds=1)
        def verify(timeout):
            calls.append(clock.stamp())
            return observation()
        result,_,_=self.execute([],clock=stamp,sleep=clock.sleep,observe=verify,resume=initial)
        self.assertEqual(result["state"],"CI_PASS")
        self.assertEqual(clock.delays,[45])
        self.assertEqual(result["checks"],2)
        self.assertEqual(result["pendingRetryAfterSeconds"],0)
        self.assertEqual(result["budget"]["deadlineAt"],initial["budget"]["deadlineAt"])
        self.assertEqual((datetime.fromisoformat(calls[1])-datetime.fromisoformat(calls[0])).total_seconds(),46)

    def test_transient_retry_survives_missing_or_regressing_clock(self):
        for clock_failure, reason in ((None, "OBSERVE_CLOCK"),
                                      ("2026-12-05T05:00:00Z", "CLOCK_REGRESSED"),
                                      ("unparseable", "INVALID_CLOCK")):
            with self.subTest(reason=reason):
                clock = Clock()
                failed = False
                seen = []

                def stamp():
                    return clock_failure if failed else clock.stamp()

                def provider_failure(_timeout):
                    nonlocal failed
                    seen.append(clock.now)
                    failed = True
                    raise TimeoutError("synthetic transport timeout")

                paused, _, saved = self.execute([], clock=stamp, sleep=clock.sleep,
                                                observe=provider_failure)
                self.assertEqual((paused["state"], paused["reason"]), ("PENDING_CI", reason))
                self.assertEqual(paused["pendingObservationDelaySeconds"], 5)
                self.assertEqual(paused["consecutiveObservationFailures"], 1)
                self.assertIsNone(paused["nextCheckAt"])
                self.assertEqual(saved[-1], paused)
                failed = False
                clock.now += timedelta(seconds=1)

                def recovered(_timeout):
                    seen.append(clock.now)
                    return observation()

                done, _, _ = self.execute([], clock=stamp, sleep=clock.sleep,
                                           observe=recovered, resume=paused)
                self.assertEqual(clock.delays, [5])
                self.assertEqual((seen[1] - seen[0]).total_seconds(), 6)
                self.assertEqual(done["budget"]["deadlineAt"], paused["budget"]["deadlineAt"])
                self.assertEqual((done["state"], done["checks"]), ("CI_PASS", 2))

    def test_malformed_clock_checkpoints_without_reading_or_resetting_budget(self):
        budget = start_budget(START, minutes=32)

        def unexpected(_timeout):
            self.fail("no remote observation with an invalid clock")

        result, _, saved = self.execute([], budget=budget,
                                        clock=lambda: "2026-12-05T07:40:00",
                                        read_ref=unexpected, observe=unexpected)
        self.assertEqual((result["state"], result["reason"]), ("PENDING_CI", "INVALID_CLOCK"))
        self.assertEqual(result["checks"], 0)
        self.assertEqual(result["budget"], budget)
        self.assertEqual(saved, [result])

    def test_malformed_clock_preserves_provider_hold_on_resume(self):
        from autopilot.ci_wait import RetryAfter

        clock = Clock()
        clock_bad = False
        seen = []

        def stamp():
            return "invalid time" if clock_bad else clock.stamp()

        def rate_limited(_timeout):
            nonlocal clock_bad
            seen.append(clock.now)
            clock_bad = True
            raise RetryAfter(45)

        paused, _, saved = self.execute([], clock=stamp, sleep=clock.sleep, observe=rate_limited)
        self.assertEqual((paused["state"], paused["reason"]), ("PENDING_CI", "INVALID_CLOCK"))
        self.assertEqual(paused["pendingRetryAfterSeconds"], 45)
        self.assertIsNone(paused["nextCheckAt"])
        self.assertEqual(saved[-1], paused)
        clock_bad = False
        clock.now += timedelta(seconds=1)

        def verified(_timeout):
            seen.append(clock.now)
            return observation()

        done, _, _ = self.execute([], clock=stamp, sleep=clock.sleep, observe=verified, resume=paused)
        self.assertEqual(clock.delays, [45])
        self.assertEqual((seen[1]-seen[0]).total_seconds(), 46)
        self.assertEqual(done["budget"]["deadlineAt"], paused["budget"]["deadlineAt"])
        self.assertEqual((done["state"], done["checks"]), ("CI_PASS", 2))

    def test_clock_transport_failure_is_checkpointed_before_any_provider_read(self):
        budget = start_budget(START, minutes=32)

        def unavailable():
            raise TimeoutError("local clock adapter unavailable")

        def unexpected(_timeout):
            self.fail("no provider read without a trusted clock")

        result, _, saved = self.execute([], budget=budget, clock=unavailable,
                                        read_ref=unexpected, observe=unexpected)
        self.assertEqual((result["state"], result["reason"]),
                         ("PENDING_CI", "CLOCK_READ_FAILED"))
        self.assertEqual(result["checks"], 0)
        self.assertEqual(result["consecutiveObservationFailures"], 0)
        self.assertEqual(result["budget"], budget)
        self.assertEqual(saved, [result])

    def test_clock_transport_failure_preserves_retry_after_without_provider_retry(self):
        from autopilot.ci_wait import RetryAfter

        clock = Clock()
        clock_unavailable = False
        reads = []

        def stamp():
            if clock_unavailable:
                raise OSError("clock detached")
            return clock.stamp()

        def rate_limited(_timeout):
            nonlocal clock_unavailable
            reads.append(clock.now)
            clock_unavailable = True
            raise RetryAfter(45)

        paused, _, saved = self.execute([], clock=stamp, sleep=clock.sleep, observe=rate_limited)
        self.assertEqual((paused["state"], paused["reason"]),
                         ("PENDING_CI", "CLOCK_READ_FAILED"))
        self.assertEqual(paused["pendingRetryAfterSeconds"], 45)
        self.assertEqual(paused["consecutiveObservationFailures"], 0)
        self.assertEqual(len(reads), 1)
        self.assertEqual(clock.delays, [])
        self.assertEqual(saved[-1], paused)
        clock_unavailable = False
        clock.now += timedelta(seconds=2)

        def verified(_timeout):
            reads.append(clock.now)
            return observation()

        done, _, _ = self.execute([], clock=stamp, sleep=clock.sleep,
                                 observe=verified, resume=paused)
        self.assertEqual(clock.delays, [45])
        self.assertEqual((reads[1] - reads[0]).total_seconds(), 47)
        self.assertEqual(done["budget"]["deadlineAt"], paused["budget"]["deadlineAt"])
        self.assertEqual((done["state"], done["checks"]), ("CI_PASS", 2))

    def test_unimplemented_clock_preserves_provider_hold_without_early_retry(self):
        from autopilot.ci_wait import RetryAfter

        clock = Clock()
        clock_available = True
        reads = []

        def stamp():
            if not clock_available:
                raise NotImplementedError("host does not supply a clock")
            return clock.stamp()

        def limited(_timeout):
            nonlocal clock_available
            clock_available = False
            reads.append(clock.now)
            raise RetryAfter(35)

        paused, _, saved = self.execute([], clock=stamp, sleep=clock.sleep, observe=limited)
        self.assertEqual((paused["state"], paused["reason"]),
                         ("PENDING_CI", "CLOCK_READ_FAILED"))
        self.assertEqual(paused["pendingRetryAfterSeconds"], 35)
        self.assertIsNone(paused["nextCheckAt"])
        self.assertEqual(paused["checks"], len(reads))
        self.assertEqual(len(reads), 1)
        self.assertEqual(clock.delays, [])
        self.assertEqual(saved[-1], paused)

        clock_available = True
        clock.now += timedelta(seconds=2)

        def final(_timeout):
            reads.append(clock.now)
            return observation()

        done, _, _ = self.execute([], clock=stamp, sleep=clock.sleep, observe=final, resume=paused)
        self.assertEqual((done["state"], done["checks"]), ("CI_PASS", 2))
        self.assertEqual(done["budget"]["deadlineAt"], paused["budget"]["deadlineAt"])
        self.assertEqual(clock.delays, [35])
        self.assertEqual(reads[1] - reads[0], timedelta(seconds=37))

    def test_unimplemented_checkpoint_writer_stops_before_an_unrecorded_read_or_pause(self):
        from autopilot.ci_wait import CheckpointWriteError, RetryAfter

        for fail_at in ("OBSERVATION_PENDING", "RETRY_AFTER_CLOCK_PENDING"):
            with self.subTest(fail_at=fail_at):
                clock, events, calls, saves = Clock(), [], [], []

                def persist(state):
                    if state["reason"] == fail_at:
                        raise NotImplementedError("executor has no durable writer")
                    saves.append(state)

                def limited(_timeout):
                    calls.append(clock.now)
                    raise RetryAfter(35)

                with self.assertRaises(CheckpointWriteError) as failure:
                    self.execute([], clock=clock.stamp, observe=limited,
                                 sleep=clock.sleep, persist=persist, on_wait=events.append)
                self.assertIsInstance(failure.exception.__cause__, NotImplementedError)
                self.assertEqual(len(calls), int(fail_at == "RETRY_AFTER_CLOCK_PENDING"))
                self.assertEqual(len(saves), len(calls))
                self.assertEqual(clock.delays, [])
                self.assertEqual(events, [])

    def test_unimplemented_observation_adapter_preserves_checkpoint_without_retry(self):
        for unavailable, calls, advance in (
            ("first_ref", ["ref"], 2),
            ("observe", ["ref", "observe"], 2),
            ("second_ref", ["ref", "observe", "ref"], 2),
            ("second_ref", ["ref", "observe", "ref"], 60),
        ):
            with self.subTest(unavailable=unavailable, advance=advance):
                clock, actual = Clock(), []
                budget = start_budget(START, minutes=1)

                def ref(timeout):
                    actual.append("ref")
                    if (unavailable == "first_ref"
                            or unavailable == "second_ref" and actual.count("ref") == 2):
                        clock.now += timedelta(seconds=advance)
                        raise NotImplementedError("adapter unavailable")
                    return SHA, TREE

                def observe(timeout):
                    actual.append("observe")
                    if unavailable == "observe":
                        clock.now += timedelta(seconds=advance)
                        raise NotImplementedError("adapter unavailable")
                    return observation()

                result, _, saved = self.execute(
                    [], read_ref=ref, observe=observe, clock=clock.stamp,
                    sleep=clock.sleep, budget=budget,
                )
                reason = ("TIME_END" if advance == 60 else
                          "CI_OBSERVER_UNAVAILABLE" if unavailable == "observe" else
                          "REF_READER_UNAVAILABLE")
                self.assertEqual((result["state"], result["reason"]), ("PENDING_CI", reason))
                self.assertEqual(result["consecutiveObservationFailures"], 0)
                self.assertIsNone(result["nextCheckAt"])
                self.assertEqual(result["budget"]["deadlineAt"], budget["deadlineAt"])
                self.assertEqual(datetime.fromisoformat(result["budget"]["lastObservedAt"]), clock.now)
                self.assertEqual(actual, calls)
                self.assertEqual(saved[-1], result)
                self.assertEqual(clock.delays, [])

    def test_unreconciled_workflow_pass_does_not_replace_prior_evidence(self):
        for fault in ("unavailable", "moved", "expired"):
            with self.subTest(fault=fault):
                clock, calls = Clock(), []
                budget = start_budget(START, minutes=1)
                prior, _, _ = self.execute(
                    [observation("in_progress", None)], clock=clock.stamp,
                    sleep=None, budget=budget,
                )
                self.assertEqual(prior["state"], "PENDING_CI")
                self.assertTrue(prior["workflows"])
                clock.now = datetime.fromisoformat(prior["nextCheckAt"])

                def ref(timeout):
                    calls.append(timeout)
                    if len(calls) == 1:
                        return SHA, TREE
                    if fault == "unavailable":
                        raise NotImplementedError("ref reader unavailable")
                    if fault == "moved":
                        return "c" * 40, TREE
                    clock.now = datetime.fromisoformat(budget["deadlineAt"])
                    return SHA, TREE

                result, _, saved = self.execute(
                    [observation()], read_ref=ref, clock=clock.stamp,
                    sleep=None, budget=budget, resume=prior,
                )
                self.assertEqual(result["reason"], {
                    "unavailable": "REF_READER_UNAVAILABLE",
                    "moved": "REF_CHANGED",
                    "expired": "TIME_END",
                }[fault])
                self.assertEqual(len(calls), 2)
                self.assertEqual(result["workflows"], prior["workflows"])
                self.assertEqual(saved[-1], result)

    def test_incomplete_ref_snapshot_is_not_evidence_of_a_moved_branch(self):
        for invalid in (None, (SHA, None), ("a" * 7, TREE)):
            for final_read in (False, True):
                with self.subTest(invalid=invalid, final_read=final_read):
                    clock, ref_calls, observation_calls = Clock(), [], []

                    def read_ref(timeout):
                        ref_calls.append(timeout)
                        if final_read and len(ref_calls) == 1:
                            return SHA, TREE
                        clock.now += timedelta(seconds=2)
                        return invalid

                    def observe(timeout):
                        observation_calls.append(timeout)
                        return observation()

                    stopped, _, saved = self.execute(
                        [], observe=observe, read_ref=read_ref,
                        clock=clock.stamp, sleep=clock.sleep,
                    )
                    self.assertEqual((stopped["state"], stopped["reason"]),
                                     ("PENDING_CI", "INVALID_OBSERVATION"))
                    self.assertEqual(stopped["nextAction"], "RECHECK_CI")
                    self.assertEqual(stopped["workflows"], [])
                    self.assertEqual(len(ref_calls), 2 if final_read else 1)
                    self.assertEqual(len(observation_calls), int(final_read))
                    self.assertEqual(stopped["checks"], 1)
                    self.assertEqual(clock.delays, [])
                    self.assertEqual(datetime.fromisoformat(stopped["budget"]["lastObservedAt"]),
                                     datetime.fromisoformat(START) + timedelta(seconds=2))
                    self.assertEqual(saved[-1], stopped)

    def test_invalid_remote_evidence_retains_checkpoint(self):
        result,_,saved=self.execute([{"unknown":{}}])
        self.assertEqual(result["state"],"PENDING_CI")
        self.assertEqual(result["reason"],"INVALID_OBSERVATION")
        self.assertEqual(saved[-1],result)

    def test_invalid_observation_after_deadline_records_fresh_budget(self):
        clock, calls = Clock(), []
        budget = start_budget(START, minutes=1)

        def invalid(timeout):
            calls.append(timeout)
            clock.now += timedelta(seconds=60)
            return {"unknown": {}}

        result, _, saved = self.execute(
            [], observe=invalid, clock=clock.stamp,
            sleep=clock.sleep, budget=budget,
        )
        self.assertEqual((result["state"], result["reason"]),
                         ("PENDING_CI", "TIME_END"))
        self.assertEqual(result["budget"]["deadlineAt"], budget["deadlineAt"])
        self.assertEqual(datetime.fromisoformat(result["budget"]["lastObservedAt"]), clock.now)
        self.assertEqual(result["checks"], 1)
        self.assertEqual(len(calls), 1)
        self.assertEqual(clock.delays, [])
        self.assertEqual(saved[-1], result)

    def test_timer_that_returns_early_never_spins(self):
        result,_,_=self.execute([{}],sleep=lambda seconds:None)
        self.assertEqual(result["reason"],"TIMER_INCOMPLETE")
        self.assertEqual(result["checks"],1)

    def test_fractional_timer_completion_uses_exact_observation_target(self):
        for report in (False, True):
            for early_us in (0, 1):
                with self.subTest(report=report, early_us=early_us):
                    clock, events = Clock(), []
                    target = clock.now + timedelta(seconds=15)

                    def persist(state):
                        if state["reason"] == "PAUSE":
                            clock.now += timedelta(microseconds=250000)

                    def sleep(seconds):
                        requested = clock.now + timedelta(seconds=seconds)
                        clock.delays.append(seconds)
                        if requested >= target:
                            clock.now = target - timedelta(microseconds=early_us)
                        else:
                            clock.now = requested

                    result, _, _ = self.execute(
                        [{}, observation()], clock=clock.stamp, sleep=sleep,
                        persist=persist, on_wait=events.append if report else None,
                    )
                    expected = ("PENDING_CI", "TIMER_INCOMPLETE", 1) if early_us else (
                        "CI_PASS", "ALL_REQUIRED_PASSED", 2)
                    self.assertEqual((result["state"], result["reason"], result["checks"]),
                                     expected)
                    self.assertEqual(clock.now, target - timedelta(microseconds=early_us))
                    if report:
                        self.assertEqual(any(e["status"] == "WAIT_FINISHED" for e in events),
                                         not early_us)

    def test_resume_cannot_change_deadline(self):
        initial,_,_=self.execute([{}],sleep=None)
        with self.assertRaises(ValueError):
            self.execute([observation()],resume=initial,budget=start_budget(START,minutes=33))


    def test_default_polling_does_not_stop_after_nine_minutes(self):
        result,clock,_=self.execute([{}]*30+[observation()])
        self.assertEqual(result["state"],"CI_PASS")
        self.assertEqual(result["checks"],31)
        self.assertGreater(sum(clock.delays),1800-120)
        self.assertLess(sum(clock.delays),1920)

    def test_ci_wait_window_never_extends_command_deadline(self):
        for minutes in (32,35,60):
            with self.subTest(minutes=minutes):
                result,clock,_=self.execute([{}]*50,budget=start_budget(START,minutes=minutes))
                self.assertEqual(result["state"],"PENDING_CI")
                self.assertGreater(sum(clock.delays),1700)
                self.assertLessEqual(sum(clock.delays),min(minutes*60,2100)-10)
                self.assertEqual(result["budget"]["deadlineAt"],
                                 start_budget(START,minutes=minutes)["deadlineAt"])

    def test_transient_observation_failure_retries_twice(self):
        attempts=[]
        def observe(timeout):
            attempts.append(timeout)
            if len(attempts)<3:
                raise OSError("transient read")
            return observation()
        result,clock,saved=self.execute([],observe=observe)
        self.assertEqual(result["state"],"CI_PASS")
        self.assertEqual(len(attempts),3)
        self.assertEqual(clock.delays,[5,15])
        self.assertEqual(result["consecutiveObservationFailures"],0)
        self.assertTrue(any(x.get("consecutiveObservationFailures")==2 for x in saved))

    def test_third_transient_failure_at_deadline_preserves_end_observation(self):
        clock, calls = Clock(), []
        budget = start_budget(START, minutes=1)

        def transient(timeout):
            calls.append(timeout)
            if len(calls) == 3:
                clock.now += timedelta(seconds=40)
            raise TimeoutError("fixture observation timeout")

        result, _, saved = self.execute(
            [], observe=transient, clock=clock.stamp,
            sleep=clock.sleep, budget=budget,
        )
        self.assertEqual((result["state"], result["reason"]), ("PENDING_CI", "TIME_END"))
        self.assertEqual(result["consecutiveObservationFailures"], 3)
        self.assertEqual(result["checks"], 3)
        self.assertEqual(result["budget"]["deadlineAt"], budget["deadlineAt"])
        self.assertEqual(datetime.fromisoformat(result["budget"]["lastObservedAt"]), clock.now)
        self.assertEqual(clock.delays, [5, 15])
        self.assertEqual(saved[-1], result)

    def test_third_transient_failure_preserves_pending_evidence(self):
        attempts=[]
        def observe(timeout):
            attempts.append(timeout)
            raise TimeoutError("read")
        result,clock,_=self.execute([],observe=observe)
        self.assertEqual(result["state"],"PENDING_CI")
        self.assertEqual(result["reason"],"OBSERVATION_RETRY_LIMIT")
        self.assertEqual(len(attempts),3)
        self.assertEqual(clock.delays,[5,15])
        self.assertEqual(result["consecutiveObservationFailures"],3)

    def test_explicit_legacy_cap_remains_unchanged_on_resume(self):
        initial,_,_=self.execute([{}],sleep=None,max_checks=12)
        result,clock,_=self.execute([observation()],resume=initial)
        self.assertEqual(result["state"],"CI_PASS")
        self.assertEqual(result["maxChecks"],12)
        self.assertEqual(clock.delays,[15])

    def test_persistence_failure_is_not_classified_as_provider_error(self):
        written=[]
        def persist(snapshot):
            written.append(snapshot["state"])
            if snapshot["state"]=="CI_PASS":
                raise OSError("checkpoint unavailable")
        with self.assertRaises((OSError,RuntimeError)):
            self.execute([observation()],persist=persist)
        self.assertEqual(written[-1],"CI_PASS")

    def test_checkpoint_serialization_type_error_stops_before_provider_read(self):
        from autopilot.ci_wait import CheckpointWriteError

        calls = []

        def persist(_snapshot):
            raise TypeError("fixture cannot serialize checkpoint")

        with self.assertRaises(CheckpointWriteError) as failure:
            self.execute([], persist=persist, observe=lambda timeout: calls.append(timeout))
        self.assertIsInstance(failure.exception.__cause__, TypeError)
        self.assertEqual(calls, [])

    def test_wait_report_serialization_type_error_preserves_hold(self):
        clock = Clock()
        calls, events = [], []

        def observe(timeout):
            calls.append(timeout)
            return {}

        def report(event):
            events.append(event["status"])
            raise TypeError("fixture cannot encode event")

        result, _, saved = self.execute([], observe=observe, clock=clock.stamp,
                                        sleep=clock.sleep, on_wait=report)
        self.assertEqual((result["state"], result["reason"]), ("PENDING_CI", "WAIT_REPORT_FAILED"))
        self.assertEqual(result["consecutiveObservationFailures"], 0)
        self.assertIsNotNone(result["nextCheckAt"])
        self.assertEqual(saved[-1], result)
        self.assertEqual(len(calls), 1)
        self.assertEqual(clock.delays, [])
        self.assertEqual(events, ["WAIT_INTENT"])

    def test_long_embargo_wait_reports_without_early_provider_read(self):
        from autopilot.ci_wait import RetryAfter
        calls, events = [], []
        def read(timeout):
            calls.append(len(events))
            if len(calls)==1:
                raise RetryAfter(145)
            return observation()
        result,clock,_=self.execute([],observe=read,on_wait=events.append)
        self.assertEqual(result["state"],"CI_PASS")
        self.assertEqual(clock.delays,[10]*14+[5])
        self.assertEqual([e["status"] for e in events],
                         ["WAIT_INTENT"]+["WAITING"]*14+["WAIT_FINISHED"])
        self.assertEqual([e["waitingSeconds"] for e in events if e["status"]=="WAITING"],list(range(10,145,10)))
        self.assertEqual(calls,[0,16])

    def test_slow_wait_reporter_cannot_sleep_after_deadline(self):
        clock=Clock()
        events=[]
        def report(event):
            events.append(event["status"])
            if event["status"]=="WAIT_INTENT":
                clock.now+=timedelta(seconds=60)
        result,_,_=self.execute([{}],clock=clock.stamp,sleep=clock.sleep,
            on_wait=report,budget=start_budget(START,minutes=1),reserve_seconds=10)
        self.assertEqual(result["state"],"PENDING_CI")
        self.assertEqual(result["reason"],"TIME_END")
        self.assertEqual(result["checks"],1)
        self.assertEqual(clock.delays,[])
        self.assertEqual(events,["WAIT_INTENT"])
        self.assertIsNotNone(result["nextCheckAt"])

    def test_elapsed_reporting_time_reduces_sleep_not_provider_hold(self):
        clock=Clock()
        def report(event):
            if event["status"]=="WAIT_INTENT":
                clock.now+=timedelta(seconds=5)
        result,_,_=self.execute([{},observation()],clock=clock.stamp,
            sleep=clock.sleep,on_wait=report)
        self.assertEqual(result["state"],"CI_PASS")
        self.assertEqual(clock.delays,[10])
        self.assertEqual((clock.now-datetime.fromisoformat(START)).total_seconds(),15)

    def test_early_timer_does_not_emit_false_wait_finished(self):
        events=[]
        result,_,_=self.execute([{}],sleep=lambda seconds:None,on_wait=events.append)
        self.assertEqual(result["reason"],"TIMER_INCOMPLETE")
        self.assertEqual([e["status"] for e in events],["WAIT_INTENT"])

    def test_callback_cannot_reduce_original_required_workflow_scope(self):
        requirements={11:["unit"],12:["integration"]}
        def observe(timeout):
            requirements.pop(12,None)
            return observation()
        result,_,saved=self.execute([],requirements=requirements,
            observe=observe,max_checks=1)
        self.assertEqual(result["state"],"PENDING_CI")
        self.assertEqual(result["requirements"],[[11,["unit"]],[12,["integration"]]])
        self.assertEqual(saved[-1],result)

    def test_callback_cannot_reduce_original_required_job_scope(self):
        requirements={11:["unit","integration"]}
        def observe(timeout):
            requirements[11].remove("integration")
            return observation()
        result,_,_=self.execute([],requirements=requirements,
            observe=observe,max_checks=1)
        self.assertEqual(result["state"],"PENDING_CI")
        self.assertEqual(result["requirements"],[[11,["unit","integration"]]])

    def test_callable_timer_stub_keeps_wait_pending_without_a_second_ci_read(self):
        clock, observations, events = Clock(), [], []

        def observe(timeout):
            observations.append(timeout)
            return {}

        def unavailable(seconds):
            clock.now += timedelta(seconds=2)
            raise NotImplementedError("This host has no timer")

        result, _, saved = self.execute(
            [], observe=observe, clock=clock.stamp, sleep=unavailable,
            on_wait=events.append,
        )
        self.assertEqual((result["state"], result["reason"]),
                         ("PENDING_CI", "TIMER_UNAVAILABLE"))
        self.assertEqual(len(observations), 1)
        self.assertEqual(result["checks"], 1)
        self.assertEqual([it["status"] for it in events], ["WAIT_INTENT"])
        self.assertEqual(datetime.fromisoformat(result["nextCheckAt"]),
                         datetime.fromisoformat(START) + timedelta(seconds=15))
        self.assertEqual(datetime.fromisoformat(result["budget"]["lastObservedAt"]), clock.now)
        self.assertEqual(saved[-1], result)
