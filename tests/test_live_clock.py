import unittest
from autopilot.live_clock import timestamp, time_marker
from autopilot.time_budget import start_budget
from autopilot.verbose import operation_event, debug_event

class LiveClockTests(unittest.TestCase):
    def setUp(self):
        self.budget=start_budget("2026-12-03T11:00:00Z",minutes=10)
    def test_timezone_and_unknown(self):
        self.assertEqual(timestamp(None),{"observedAt":None,"localTime":None})
        self.assertEqual(timestamp("2026-12-03T11:00:00Z")["localTime"],
                         "2026-12-03T12:00:00+01:00")
        self.assertEqual(timestamp("2026-07-01T11:00:00Z")["localTime"],
                         "2026-07-01T13:00:00+02:00")
        with self.assertRaises(ValueError): timestamp("2026-12-03T11:00:00")
    def test_marker_default_and_no_duplicate(self):
        early=time_marker(self.budget,"2026-12-03T11:00:59Z")
        self.assertIsNone(early["marker"])
        due=time_marker(early["budget"],"2026-12-03T11:01:00Z")
        self.assertEqual(due["marker"]["text"],"🤖 [AP] [2026-12-03T12:01:00+01:00] [TIME]")
        self.assertEqual(due["marker"]["remainingSeconds"],540)
        self.assertEqual(due["budget"]["deadlineAt"],self.budget["deadlineAt"])
        again=time_marker(due["budget"],"2026-12-03T11:01:00Z",last_marker_at=due["lastMarkerAt"])
        self.assertIsNone(again["marker"])
        late=time_marker(again["budget"],"2026-12-03T11:09:59Z",last_marker_at=due["lastMarkerAt"])
        self.assertEqual(late["marker"]["elapsedSeconds"],599)
    def test_regression_missing_and_deadline(self):
        first=time_marker(self.budget,"2026-12-03T11:03:00Z")
        for now,state in ((None,"OBSERVE_CLOCK"),("2026-12-03T11:02:00Z","CLOCK_REGRESSED"),
                          ("2026-12-03T11:10:00Z","TIME_END")):
            r=time_marker(first["budget"],now,last_marker_at=first["lastMarkerAt"])
            self.assertEqual(r["state"],state)
            self.assertIsNone(r["marker"])
    def test_invalid_fresh_marker_clock_preserves_budget_and_marker_watermarks(self):
        first = time_marker(self.budget, "2026-12-03T11:01:00Z")
        args = {"last_marker_at": first["lastMarkerAt"]}
        for bad in ("not-a-clock", "2026-12-03T11:03:00", False,
                    "0001-01-01T00:00:00+01:00"):
            with self.subTest(bad=bad):
                row = time_marker(first["budget"], bad, **args)
                self.assertEqual(row["state"], "OBSERVE_CLOCK")
                self.assertEqual(row["freshClock"], "INVALID")
                self.assertIsNone(row["marker"])
                self.assertEqual(row["budget"], first["budget"])
                self.assertEqual(row["lastMarkerAt"], first["lastMarkerAt"])
        with self.assertRaises(ValueError):
            time_marker({**first["budget"], "lastObservedAt": "bad"}, "bad", **args)
        with self.assertRaises(ValueError):
            time_marker(first["budget"], "bad", last_marker_at="2026-12-03T11:02:00Z")
        recovered = time_marker(first["budget"], "2026-12-03T11:03:00Z", **args)
        self.assertEqual(recovered["marker"]["observedAt"], "2026-12-03T11:03:00+00:00")
        self.assertEqual(recovered["budget"]["deadlineAt"], first["budget"]["deadlineAt"])

    def test_valid_intervals_and_marker_bounds(self):
        for interval in (True,0,6,2.5):
            with self.assertRaises(ValueError): time_marker(self.budget,None,interval_minutes=interval)
        self.assertIsNotNone(time_marker(self.budget,"2026-12-03T11:02:00Z",interval_minutes=2)["marker"])
        self.assertIsNone(time_marker(self.budget,"2026-12-03T11:04:59Z",interval_minutes=5)["marker"])
        with self.assertRaises(ValueError):
            time_marker(self.budget,None,last_marker_at="2026-12-03T11:01:00Z")
    def test_event_timestamps_use_observations(self):
        e=operation_event(sequence=1,goal_id="G1",task_id="T1",integration="GitHub",
            operation="read",status="STARTED",verified_units=0,target_units=24,
            evidence=[],next_operation="read",observed_at="2026-12-03T11:00:00Z")
        self.assertEqual(e["observedAt"],"2026-12-03T11:00:00+00:00")
        self.assertEqual(e["localTime"],"2026-12-03T12:00:00+01:00")
        d=debug_event(sequence=1,stage="WRITE",status="UNKNOWN",code="NOT_ATTEMPTED",
                      attempted=False)
        self.assertIsNone(d["observedAt"])
        self.assertIsNone(d["localTime"])

    def test_noncanonical_offset_minutes_rejected(self):
        for offset in ('+00:60', '-01:99', '+12:99'):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                timestamp('2026-12-03T11:00:00' + offset)


    def test_ascii_marker_preserves_actual_timestamp(self):
        a=time_marker(self.budget,"2026-12-03T11:03:00Z",ascii_only=True)
        self.assertEqual(a["marker"]["text"],"[AP] [2026-12-03T12:03:00+01:00] [TIME]")
        self.assertEqual(a["marker"]["remainingSeconds"],420)
        self.assertEqual(a["budget"]["deadlineAt"],self.budget["deadlineAt"])

    def test_invalid_ascii_preference_rejected(self):
        for value in (1,"yes",None):
            with self.subTest(value=value),self.assertRaises(ValueError):
                time_marker(self.budget,None,ascii_only=value)

class CooperativeHeartbeatTests(unittest.TestCase):
    def due(self, now, **kw):
        from autopilot.live_clock import heartbeat_due
        return heartbeat_due(**{"started_at":"2026-12-04T16:00:00Z",
            "last_emitted_at":"2026-12-04T16:00:00Z",
            "last_observed_at":"2026-12-04T16:00:00Z","observed_at":now,**kw})

    def test_sixty_seconds_and_late_gap_single_unconfirmed_marker(self):
        self.assertEqual(self.due("2026-12-04T16:00:59Z")["state"],"NOT_DUE")
        for now,gap in (("2026-12-04T16:01:00Z",60),("2026-12-04T16:10:00Z",600)):
            r=self.due(now)
            self.assertEqual((r["state"],r["gapSeconds"]),("DUE",gap))
            self.assertEqual(r["marker"]["delivery"],"UNCONFIRMED")
            self.assertTrue(r["marker"]["text"].startswith("🤖 [AP] [2026-12-04T17:"))
            self.assertTrue(r["marker"]["text"].endswith("] [TIME]"))

    def test_actual_message_resets_gap_not_observation(self):
        r=self.due("2026-12-04T16:01:00Z",last_emitted_at="2026-12-04T16:00:40Z",
                   last_observed_at="2026-12-04T16:00:50Z")
        self.assertEqual(r["state"],"NOT_DUE")

    def test_missing_regressed_disabled_and_ascii(self):
        self.assertEqual(self.due(None)["state"],"TIME_UNKNOWN")
        self.assertEqual(self.due("2026-12-04T15:59:59Z")["state"],"CLOCK_REGRESSED")
        self.assertEqual(self.due(None,enabled=False)["state"],"DISABLED")
        self.assertEqual(self.due("2026-12-04T16:01:00Z",ascii_only=True)["marker"]["text"],
                         "[AP] [2026-12-04T17:01:00+01:00] [TIME]")
        self.assertEqual(self.due("2026-12-04T16:01:00Z",interval_seconds=120)["state"],"NOT_DUE")


class WaitHeartbeatTests(unittest.TestCase):
    def test_wait_marker_truthful_and_not_replayed(self):
        from autopilot.live_clock import wait_heartbeat
        base = dict(wait_started_at="2026-12-05T10:00:00Z", integration="GitHub",
                    last_emitted_at="2026-12-05T10:00:00Z",
                    last_observed_at="2026-12-05T10:00:00Z")
        self.assertIsNone(wait_heartbeat(**base, observed_at="2026-12-05T10:00:09Z")["marker"])
        first = wait_heartbeat(**base, observed_at="2026-12-05T10:00:10Z")
        self.assertEqual(first["marker"]["diagnosticPhase"], "SLOW")
        self.assertIsNone(wait_heartbeat(**base, observed_at="2026-12-05T10:00:59Z",
                                        interval_seconds=60)["marker"])
        result = wait_heartbeat(**base, observed_at="2026-12-05T10:04:00Z")
        self.assertEqual(result["marker"]["waitingSeconds"], 240)
        self.assertEqual(result["marker"]["transportState"], "UNKNOWN")
        self.assertEqual(result["marker"]["delivery"], "UNCONFIRMED")
        self.assertIn("[WAIT] GitHub", result["marker"]["text"])
        base.update(last_emitted_at="2026-12-05T10:04:00Z",
                    last_observed_at="2026-12-05T10:04:00Z")
        self.assertIsNone(wait_heartbeat(**base, observed_at="2026-12-05T10:04:01Z")["marker"])
        self.assertEqual(wait_heartbeat(**base, observed_at=None)["state"], "TIME_UNKNOWN")
        base["integration"] = "GitHub\\nsecret"
        with self.assertRaises(ValueError):
            wait_heartbeat(**base, observed_at=None)


class StallDiagnosticTests(unittest.TestCase):
    def observation(self, elapsed, **kw):
        from datetime import datetime, timedelta, timezone
        from autopilot.live_clock import wait_diagnostic
        start = datetime(2026, 12, 5, 10, tzinfo=timezone.utc)
        now = None if elapsed is None else (start + timedelta(seconds=elapsed)).isoformat()
        return wait_diagnostic(**{"started_at": start.isoformat(),
            "last_progress_at": start.isoformat(), "last_observed_at": start.isoformat(),
            "observed_at": now, **kw})

    def test_exact_thresholds_and_no_fake_failure(self):
        for elapsed, phase in ((0,"ACTIVE"),(9,"ACTIVE"),(10,"SLOW"),(20,"WATCH"),
                              (29,"WATCH"),(30,"STALL"),(59,"STALL"),(60,"RECOVERY"),
                              (119,"RECOVERY"),(120,"CHECKPOINT"),(179,"CHECKPOINT"),(180,"CHECKPOINT"),(479,"CHECKPOINT"),(480,"CHECKPOINT")):
            with self.subTest(elapsed=elapsed):
                row = self.observation(elapsed)
                self.assertEqual(row["phase"], phase)
                self.assertFalse(row["failureProven"])
                self.assertEqual(row["transportState"], "UNKNOWN")
                self.assertEqual(row["idleLimitReached"], elapsed >= 480)

    def test_pending_write_requires_reconciliation_not_retry(self):
        for elapsed in (30, 60, 120, 180, 600):
            self.assertEqual(self.observation(elapsed, write_pending=True)["nextAction"],
                             "RECONCILE_WRITE")

    def test_planned_wait_never_reports_stall(self):
        row = self.observation(600, planned_wait=True, write_pending=True)
        self.assertEqual((row["phase"],row["nextAction"]), ("PLANNED_WAIT","RESPECT_WAIT"))

    def test_unknown_regression_and_invalid_flags(self):
        self.assertEqual(self.observation(None)["phase"],"TIME_UNKNOWN")
        self.assertIsNone(self.observation(None)["idleLimitReached"])
        self.assertEqual(self.observation(-1)["phase"],"CLOCK_REGRESSED")
        with self.assertRaises(ValueError):
            self.observation(20, planned_wait=1)

    def test_progress_resets_idle_not_original_start(self):
        row = self.observation(180,last_progress_at="2026-12-05T10:02:50Z",
                               last_observed_at="2026-12-05T10:02:50Z")
        self.assertEqual((row["idleSeconds"],row["phase"]),(10,"SLOW"))
        self.assertEqual(row["elapsedSeconds"],180)
        self.assertFalse(row["idleLimitReached"])

    def test_wait_heartbeat_carries_advisory_phase(self):
        from autopilot.live_clock import wait_heartbeat
        row = wait_heartbeat(wait_started_at="2026-12-05T10:00:00Z",integration="GitHub",
            last_emitted_at=None,last_observed_at="2026-12-05T10:00:00Z",
            observed_at="2026-12-05T10:02:00Z",write_pending=True)
        self.assertEqual(row["marker"]["diagnosticPhase"],"CHECKPOINT")
        self.assertEqual(row["marker"]["nextAction"],"RECONCILE_WRITE")
        self.assertEqual(row["marker"]["transportState"],"UNKNOWN")

    def test_wait_heartbeat_uses_two_line_debug_contract(self):
        from autopilot.live_clock import wait_heartbeat
        base=dict(wait_started_at="2026-12-05T10:00:00Z",integration="GitHub",
                  last_emitted_at=None,last_observed_at="2026-12-05T10:00:00Z",
                  observed_at="2026-12-05T10:01:00Z",write_pending=True)
        for ascii_only,prefix in ((False,"🤖 [AP]"),(True,"[AP]")):
            with self.subTest(ascii_only=ascii_only):
                marker=wait_heartbeat(**base,ascii_only=ascii_only)["marker"]
                header,detail=marker["text"].split("\n")
                self.assertTrue(header.startswith(prefix+" [2026-12-05T11:01:00+01:00]"))
                self.assertIn("[DEBUG 4] [WAIT]",header)
                self.assertIn("[WAIT] GitHub elapsed=60s",detail)
                self.assertIn("transport=UNKNOWN",detail)
                self.assertIn("RECONCILE_WRITE",detail)
                self.assertEqual(marker["delivery"],"UNCONFIRMED")
                self.assertNotIn("\x1b",marker["text"])


class LocalTimeAvailabilityTests(unittest.TestCase):
    def test_missing_default_zone_retains_real_utc_without_inventing_local_time(self):
        from unittest.mock import patch
        from zoneinfo import ZoneInfoNotFoundError
        from autopilot.live_clock import heartbeat_due
        from autopilot.verbose import two_line_message
        start="2026-12-03T11:00:00Z"
        now="2026-12-03T11:01:00Z"
        budget=start_budget(start,minutes=5)
        with patch("autopilot.live_clock.ZoneInfo",side_effect=ZoneInfoNotFoundError("missing timezone data")):
            self.assertEqual(timestamp(now),
                {"observedAt":"2026-12-03T11:01:00+00:00","localTime":None})
            marker=time_marker(budget,now)
            self.assertIn("2026-12-03T11:01:00+00:00",marker["marker"]["text"])
            self.assertEqual(marker["budget"]["deadlineAt"],budget["deadlineAt"])
            beat=heartbeat_due(started_at=start,last_emitted_at=None,
                               last_observed_at=start,observed_at=now)
            self.assertIn("2026-12-03T11:01:00+00:00",beat["marker"]["text"])
            self.assertIn("[2026-12-03T11:01:00+00:00]",two_line_message("PLAN","Initialize",observed_at=now))
            self.assertIn("[TIME_UNKNOWN]",two_line_message("PLAN","Initialize",observed_at=None))
            with self.assertRaises(ZoneInfoNotFoundError):
                timestamp(now,zone="Invalid/Zone")

    def test_unreadable_default_timezone_does_not_drop_the_utc_marker(self):
        from unittest.mock import patch
        from autopilot.verbose import two_line_message

        now = "2026-12-03T11:01:00Z"
        budget = start_budget("2026-12-03T11:00:00Z", minutes=10)
        for error in (OSError("timezone read failed"), ValueError("invalid timezone data")):
            with self.subTest(error=type(error).__name__), patch(
                    "autopilot.live_clock.ZoneInfo", side_effect=error):
                stamp = timestamp(now)
                self.assertEqual(stamp, {"observedAt": "2026-12-03T11:01:00+00:00",
                                         "localTime": None})
                marker = time_marker(budget, now)
                self.assertIn("[2026-12-03T11:01:00+00:00]", marker["marker"]["text"])
                self.assertEqual(marker["budget"]["deadlineAt"], budget["deadlineAt"])
                self.assertIn("[2026-12-03T11:01:00+00:00]",
                              two_line_message("ACTIVE", "Verify", observed_at=now))
                with self.assertRaises(type(error)):
                    timestamp(now, zone="America/Toronto")

    def test_local_calendar_overflow_preserves_observed_utc(self):
        observed="9999-12-31T23:59:59Z"
        self.assertEqual(timestamp(observed),
            {"observedAt":"9999-12-31T23:59:59+00:00","localTime":None})

    def test_calendar_overflow_render_uses_actual_utc(self):
        from autopilot.verbose import two_line_message
        self.assertIn("[9999-12-31T23:59:59+00:00]",
                      two_line_message("PLAN","Initialize",observed_at="9999-12-31T23:59:59Z"))


class WaitCadenceAndBudgetTests(unittest.TestCase):
    def heartbeat(self, now, **kwargs):
        from autopilot.live_clock import wait_heartbeat
        return wait_heartbeat(**{"wait_started_at":"2026-12-05T10:00:00Z",
            "integration":"GitHub", "last_emitted_at":None,
            "last_observed_at":"2026-12-05T10:00:00Z", "observed_at":now, **kwargs})

    def test_planned_pause_is_distinct_from_unknown_transport_stall(self):
        now="2026-12-05T10:02:00Z"
        pause=self.heartbeat(now,planned_wait=True,idle_limit_seconds=30)
        stall=self.heartbeat(now,idle_limit_seconds=30)
        self.assertTrue(pause["marker"]["plannedWait"])
        self.assertIn("Jestem w stanie pauzy",pause["marker"]["text"])
        self.assertEqual(pause["marker"]["diagnosticPhase"],"PLANNED_WAIT")
        self.assertFalse(pause["marker"]["idleLimitReached"])
        self.assertNotIn("Jestem w stanie pauzy",stall["marker"]["text"])
        self.assertTrue(stall["marker"]["idleLimitReached"])
        self.assertFalse(stall["marker"]["failureProven"])
        self.assertEqual(stall["marker"]["idleSeconds"],120)

    def test_explicit_shorter_idle_limit_and_reconciliation(self):
        for elapsed,limit_reached in ((29,False),(30,True)):
            row=self.heartbeat("2026-12-05T10:00:"+str(elapsed)+"Z",
                               idle_limit_seconds=30,write_pending=True)
            self.assertEqual(row["diagnostic"]["idleLimitReached"],limit_reached)
            self.assertFalse(row["diagnostic"]["failureProven"])
            if limit_reached:
                self.assertEqual(row["marker"]["nextAction"],"RECONCILE_WRITE")
        for invalid in (False,0,481,2.5):
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                self.heartbeat(None,idle_limit_seconds=invalid)

    def test_late_observation_reports_one_marker_and_no_guessed_delivery(self):
        row=self.heartbeat("2026-12-05T10:04:30Z")
        self.assertEqual(row["marker"]["delivery"],"UNCONFIRMED")
        self.assertEqual(row["marker"]["waitingSeconds"],270)
        self.assertIn("idle=270s",row["marker"]["text"])
        self.assertIsNone(self.heartbeat("2026-12-05T10:04:39Z",
            last_emitted_at="2026-12-05T10:04:30Z",
            last_observed_at="2026-12-05T10:04:30Z")["marker"])


class ObservedReporterTests(unittest.TestCase):
    def test_gap_is_observation_not_stall_or_delivery_claim(self):
        from autopilot.live_clock import observed_reporter
        events=[]
        def report(*event):
            events.append(event)
            return True
        wrapped=observed_reporter(report)
        self.assertIs(observed_reporter(wrapped),wrapped)
        self.assertIsNone(observed_reporter(None))
        self.assertTrue(wrapped("PLAN","start","2026-12-05T10:00:00Z"))
        wrapped("WAIT","missing observation",None)
        wrapped("WAIT","older observation","2026-12-05T09:59:59Z")
        wrapped("OK","returned","2026-12-05T10:01:05Z")
        wrapped("OK","next","2026-12-05T10:01:06Z")
        self.assertIsNone(events[1][2])
        self.assertIn("REGRESSED_OR_OLDER",events[2][1])
        self.assertIn("reportObservationGap=65s; cause=UNKNOWN; stallUnconfirmed",events[3][1])
        self.assertNotIn("reportObservationGap",events[4][1])
        self.assertEqual(events[3][2],"2026-12-05T10:01:05Z")

    def test_bad_report_clock_emits_unknown_without_erasing_watermark(self):
        from autopilot.live_clock import ObservedReporter, display_timestamp, timestamp
        calls = []
        def report(status, detail, observed_at):
            calls.append((status, detail, display_timestamp(timestamp(observed_at))))
            return "forwarded"
        wrapped = ObservedReporter(report)
        wrapped("PLAN", "start", "2026-12-05T10:00:00Z")
        for value in ("not-a-time", "2026-12-05T10:00:15", False,
                      "0001-01-01T00:00:01+23:00"):
            with self.subTest(value=value):
                self.assertEqual(wrapped("WAIT", "poll still pending", value), "forwarded")
                self.assertEqual(calls[-1], (
                    "WAIT", "poll still pending; reportObservationClock=INVALID", "TIME_UNKNOWN"))
        wrapped("OK", "resumed", "2026-12-05T10:00:40Z")
        self.assertIn("reportObservationGap=40s; cause=UNKNOWN; stallUnconfirmed", calls[-1][1])
        self.assertEqual(len(calls), 6)


    def test_clock_annotation_cannot_hide_a_valid_maximum_length_report(self):
        from autopilot.live_clock import ObservedReporter
        from autopilot.verbose import two_line_message

        def report(status, detail, observed_at):
            return two_line_message(status, detail, observed_at=observed_at)

        wrapped = ObservedReporter(report)
        detail = "ż" * 4096
        wrapped("PLAN", "start", "2026-12-05T10:00:00Z")
        for now, expected in (("bad clock", "TIME_UNKNOWN"),
                              ("2026-12-05T09:59:59Z", "2026-12-05T10:59:59+01:00"),
                              ("2026-12-05T10:01:05Z", "2026-12-05T11:01:05+01:00")):
            with self.subTest(now=now):
                header, body = wrapped("WAIT", detail, now).splitlines()
                self.assertIn(expected, header)
                self.assertEqual(body, detail)
        self.assertIn("reportObservationGap=60s", wrapped(
            "OK", "resumed", "2026-12-05T10:02:05Z"))

    def test_explicit_gap_threshold_and_callback_failure_preserved(self):
        from autopilot.live_clock import ObservedReporter
        calls=[]
        def report(*event):
            calls.append(event)
            raise OSError("report unavailable")
        wrapped=ObservedReporter(report,gap_seconds=10)
        for seconds in ("00","10"):
            with self.assertRaisesRegex(OSError,"report unavailable"):
                wrapped("WAIT","observed","2026-12-05T10:00:"+seconds+"Z")
        self.assertIn("reportObservationGap=10s",calls[-1][1])
        for invalid in (False,0,None,1.5):
            with self.assertRaises(ValueError):
                ObservedReporter(report,gap_seconds=invalid)


class WaitFreshObservationTests(unittest.TestCase):
    def test_bad_fresh_wait_clock_is_unknown_without_erasing_watermark(self):
        from autopilot.live_clock import wait_heartbeat
        args = {
            "wait_started_at": "2026-12-08T09:00:00Z",
            "last_emitted_at": "2026-12-08T09:00:10Z",
            "last_observed_at": "2026-12-08T09:00:12Z",
            "integration": "GitHub",
        }
        for bad in ("not-a-clock", "2026-12-08T09:01:00",
                    True, "0001-01-01T00:00:00+01:00"):
            with self.subTest(bad=bad):
                row = wait_heartbeat(**args, observed_at=bad)
                self.assertEqual(row["state"], "TIME_UNKNOWN")
                self.assertEqual(row["freshClock"], "INVALID")
                self.assertIsNone(row["marker"])
                self.assertEqual(row["lastObservedAt"], "2026-12-08T09:00:12+00:00")
                self.assertEqual(row["diagnostic"]["nextAction"], "OBSERVE_CLOCK")
                self.assertFalse(row["diagnostic"]["failureProven"])
        with self.assertRaises(ValueError):
            wait_heartbeat(**dict(args, last_observed_at="bad"), observed_at="bad")
        recovered = wait_heartbeat(**args, observed_at="2026-12-08T09:00:20Z")
        self.assertEqual(recovered["state"], "DUE")
        self.assertEqual(recovered["marker"]["observedAt"], "2026-12-08T09:00:20+00:00")


class HeartbeatFreshObservationTests(unittest.TestCase):
    def test_bad_fresh_heartbeat_clock_retains_last_observed_time(self):
        from autopilot.live_clock import heartbeat_due
        args = {
            "started_at": "2026-12-08T10:00:00Z",
            "last_emitted_at": None,
            "last_observed_at": "2026-12-08T10:00:29Z",
        }
        for bad in ("not-a-clock", "2026-12-08T10:01:00", False,
                    "0001-01-01T00:00:00+01:00"):
            with self.subTest(bad=bad):
                row = heartbeat_due(**args, observed_at=bad)
                self.assertEqual(row["state"], "TIME_UNKNOWN")
                self.assertEqual(row["freshClock"], "INVALID")
                self.assertIsNone(row["marker"])
                self.assertIsNone(row["gapSeconds"])
                self.assertEqual(row["lastObservedAt"], "2026-12-08T10:00:29+00:00")
        self.assertNotIn("freshClock", heartbeat_due(**args, observed_at=None))
        self.assertEqual(heartbeat_due(**args, observed_at="2026-12-08T10:01:00Z")["state"], "DUE")
        with self.assertRaises(ValueError):
            heartbeat_due(**dict(args, last_observed_at="bad"), observed_at="bad")


class DirectWaitDiagnosticFreshObservationTests(unittest.TestCase):
    def test_bad_fresh_diagnostic_clock_preserves_pending_write_and_watermark(self):
        from autopilot.live_clock import wait_diagnostic
        args = {
            "started_at": "2026-12-08T10:00:00Z",
            "last_progress_at": "2026-12-08T10:00:10Z",
            "last_observed_at": "2026-12-08T10:00:20Z",
            "write_pending": True,
        }
        for bad in ("not-a-clock", "2026-12-08T10:01:00", False,
                    "0001-01-01T00:00:00+01:00"):
            with self.subTest(bad=bad):
                row = wait_diagnostic(**args, observed_at=bad)
                self.assertEqual(row["phase"], "TIME_UNKNOWN")
                self.assertEqual(row["freshClock"], "INVALID")
                self.assertEqual(row["nextAction"], "OBSERVE_CLOCK")
                self.assertIsNone(row["idleSeconds"])
                self.assertEqual(row["lastObservedAt"], "2026-12-08T10:00:20+00:00")
                self.assertFalse(row["failureProven"])
        self.assertNotIn("freshClock", wait_diagnostic(**args, observed_at=None))
        with self.assertRaises(ValueError):
            wait_diagnostic(**dict(args, last_progress_at="bad"), observed_at="bad")
        recovered = wait_diagnostic(**args, observed_at="2026-12-08T10:00:40Z")
        self.assertEqual(recovered["nextAction"], "RECONCILE_WRITE")
        self.assertEqual(recovered["idleSeconds"], 30)


class TimestampReuseTests(unittest.TestCase):
    def test_due_heartbeat_formats_the_already_validated_fresh_instant(self):
        from unittest.mock import patch
        from autopilot import live_clock

        observed = "2026-07-01T10:01:00.123456+01:00"
        kwargs = dict(started_at="2026-07-01T09:00:00Z", last_emitted_at=None,
                      last_observed_at="2026-07-01T09:00:00Z", observed_at=observed)
        with patch.object(live_clock, "_instant", wraps=live_clock._instant) as parse:
            result = live_clock.heartbeat_due(**kwargs)
        self.assertEqual(sum(call.args == (observed,) for call in parse.call_args_list), 1)
        self.assertEqual(result["state"], "DUE")
        self.assertEqual(result["marker"]["observedAt"], "2026-07-01T09:01:00.123456+00:00")
        self.assertEqual(result["marker"]["localTime"], "2026-07-01T11:01:00.123456+02:00")

    def test_wait_marker_reuses_elapsed_diagnostic_with_fractional_instants(self):
        from unittest.mock import patch
        from autopilot import live_clock

        start = "2026-07-01T09:00:00.123456Z"
        observed = "2026-07-01T10:01:00.623456+01:00"
        with patch.object(live_clock, "_instant", wraps=live_clock._instant) as parse:
            row = live_clock.wait_heartbeat(wait_started_at=start, integration="GitHub",
                                            last_emitted_at=None, last_observed_at=start,
                                            observed_at=observed)
        # One parse each for heartbeat and diagnostic, and a third for rendering.
        self.assertEqual(sum(call.args == (observed,) for call in parse.call_args_list), 3)
        self.assertEqual(row["marker"]["waitingSeconds"], row["diagnostic"]["elapsedSeconds"])
        self.assertEqual(row["marker"]["waitingSeconds"], 60)


class TimeMarkerParseCostTests(unittest.TestCase):
    def test_time_marker_reuses_fresh_and_saved_instants(self):
        from unittest.mock import patch
        from autopilot import live_clock, time_budget
        start = "2026-12-03T11:00:00Z"
        initial = time_budget.start_budget(start, minutes=10)
        saved = time_budget.observe_budget(initial, "2026-12-03T11:01:00Z")["budget"]
        for current, last, expected, state, marker in (
            ("2026-12-03T11:01:00Z", None, 4, "RUNNING", True),
            ("2026-12-03T12:02:00+01:00", "2026-12-03T11:01:00Z", 5, "RUNNING", True),
            (None, "2026-12-03T11:01:00Z", 4, "OBSERVE_CLOCK", False),
            ("invalid-clock", "2026-12-03T11:01:00Z", 5, "OBSERVE_CLOCK", False),
            ("2026-12-03T11:00:59Z", "2026-12-03T11:01:00Z", 5, "CLOCK_REGRESSED", False),
        ):
            with self.subTest(current=current, last=last), patch.object(
                    time_budget, "_instant", wraps=time_budget._instant) as parse, patch.object(
                    live_clock, "_instant", parse):
                result = live_clock.time_marker(saved, current, last_marker_at=last)
                self.assertEqual(result["state"], state)
                self.assertEqual(result["marker"] is not None, marker)
                self.assertEqual(result["budget"]["deadlineAt"], saved["deadlineAt"])
                if current == "invalid-clock":
                    self.assertEqual(result["freshClock"], "INVALID")
                self.assertEqual(parse.call_count, expected)
