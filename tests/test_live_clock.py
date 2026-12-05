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
        self.assertEqual(due["marker"]["text"],"🤖 🕒 2026-12-03T12:01:00+01:00")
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
        self.assertEqual(a["marker"]["text"],"[AP] [TIME] 2026-12-03T12:03:00+01:00")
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

    def test_actual_message_resets_gap_not_observation(self):
        r=self.due("2026-12-04T16:01:00Z",last_emitted_at="2026-12-04T16:00:40Z",
                   last_observed_at="2026-12-04T16:00:50Z")
        self.assertEqual(r["state"],"NOT_DUE")

    def test_missing_regressed_disabled_and_ascii(self):
        self.assertEqual(self.due(None)["state"],"TIME_UNKNOWN")
        self.assertEqual(self.due("2026-12-04T15:59:59Z")["state"],"CLOCK_REGRESSED")
        self.assertEqual(self.due(None,enabled=False)["state"],"DISABLED")
        self.assertEqual(self.due("2026-12-04T16:01:00Z",ascii_only=True)["marker"]["text"],
                         "[AP] [TIME] 2026-12-04T17:01:00+01:00")
        self.assertEqual(self.due("2026-12-04T16:01:00Z",interval_seconds=120)["state"],"NOT_DUE")


class WaitHeartbeatTests(unittest.TestCase):
    def test_wait_marker_truthful_and_not_replayed(self):
        from autopilot.live_clock import wait_heartbeat
        base = dict(wait_started_at="2026-12-05T10:00:00Z", integration="GitHub",
                    last_emitted_at="2026-12-05T10:00:00Z",
                    last_observed_at="2026-12-05T10:00:00Z")
        self.assertIsNone(wait_heartbeat(**base, observed_at="2026-12-05T10:00:59Z")["marker"])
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
