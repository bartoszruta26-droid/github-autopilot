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
        early=time_marker(self.budget,"2026-12-03T11:02:59Z")
        self.assertIsNone(early["marker"])
        due=time_marker(early["budget"],"2026-12-03T11:03:00Z")
        self.assertEqual(due["marker"]["text"],"🤖 🕒 2026-12-03T12:03:00+01:00")
        self.assertEqual(due["marker"]["remainingSeconds"],420)
        self.assertEqual(due["budget"]["deadlineAt"],self.budget["deadlineAt"])
        again=time_marker(due["budget"],"2026-12-03T11:03:00Z",last_marker_at=due["lastMarkerAt"])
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
        for interval in (True,1,6,2.5):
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
