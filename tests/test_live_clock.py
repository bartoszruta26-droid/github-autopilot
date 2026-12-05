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
    def test_zone_conversion_reports_out_of_range_observation_consistently(self):
        edge = "9999-12-31T23:59:59Z"
        self.assertEqual(timestamp(edge, zone="UTC")["localTime"],
                         "9999-12-31T23:59:59+00:00")
        with self.assertRaisesRegex(ValueError, "outside the supported range"):
            timestamp(edge, zone="Europe/Warsaw")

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
    def test_proposed_time_marker_is_not_a_confirmed_delivery(self):
        observed = "2026-12-03T11:01:00Z"
        candidate = time_marker(self.budget, observed)
        self.assertEqual(candidate["marker"]["delivery"], "UNCONFIRMED")
        self.assertIsNone(candidate["lastConfirmedMarkerAt"])
        self.assertEqual(candidate["lastMarkerAt"], "2026-12-03T11:01:00+00:00")

        # A later observation with no delivery receipt does not reset the gap.
        unconfirmed = time_marker(candidate["budget"], "2026-12-03T11:01:30Z",
                                  last_marker_at=candidate["lastConfirmedMarkerAt"])
        self.assertIsNotNone(unconfirmed["marker"])
        confirmed = time_marker(candidate["budget"], "2026-12-03T11:01:30Z",
                                last_marker_at=candidate["lastMarkerAt"])
        self.assertIsNone(confirmed["marker"])
        self.assertEqual(confirmed["lastConfirmedMarkerAt"], candidate["lastMarkerAt"])
        self.assertEqual(confirmed["lastMarkerAt"], candidate["lastMarkerAt"])

    def test_regression_missing_and_deadline(self):
        first=time_marker(self.budget,"2026-12-03T11:03:00Z")
        for now,state in ((None,"OBSERVE_CLOCK"),("2026-12-03T11:02:00Z","CLOCK_REGRESSED"),
                          ("2026-12-03T11:10:00Z","TIME_END")):
            r=time_marker(first["budget"],now,last_marker_at=first["lastMarkerAt"])
            self.assertEqual(r["state"],state)
            self.assertIsNone(r["marker"])
    def test_marker_shares_commit_drain_window_and_stops_at_deadline(self):
        from autopilot.time_budget import commit_admission
        for now, expected in (("2026-12-03T11:08:59Z", "RUNNING"),
                              ("2026-12-03T11:09:00Z", "DRAIN"),
                              ("2026-12-03T11:10:00Z", "TIME_END")):
            with self.subTest(now=now):
                result = time_marker(self.budget, now, reserve_seconds=60)
                admission = commit_admission(self.budget, now, reserve_seconds=60)
                self.assertEqual(result["state"], expected)
                self.assertEqual(result["state"], admission["state"])
                self.assertEqual(result["budget"]["deadlineAt"], self.budget["deadlineAt"])
                if expected == "TIME_END":
                    self.assertIsNone(result["marker"])
                else:
                    self.assertIsNotNone(result["marker"])
                    self.assertEqual(result["marker"]["remainingSeconds"],
                                     admission["remainingSeconds"])
        self.assertEqual(time_marker(self.budget, "2026-12-03T11:09:00Z")["state"], "RUNNING")

    def test_marker_reserve_rejects_invalid_values_without_clock(self):
        for value in (True, -1, 86401, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                time_marker(self.budget, None, reserve_seconds=value)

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
            stamp = r["marker"]["localTime"]
            self.assertEqual(r["marker"]["text"], f"🤖 [AP] [{stamp}] [TIME]")

    def test_fall_back_repeat_has_distinct_explicit_offsets(self):
        from autopilot.live_clock import heartbeat_due
        start = "2026-10-25T00:00:00Z"
        for observed, expected in (
                ("2026-10-25T00:30:00Z", "2026-10-25T02:30:00+02:00"),
                ("2026-10-25T01:30:00Z", "2026-10-25T02:30:00+01:00")):
            with self.subTest(observed=observed):
                result = heartbeat_due(started_at=start, last_emitted_at=None,
                                       last_observed_at=start, observed_at=observed)
                self.assertEqual(result["marker"]["text"], f"🤖 [AP] [{expected}] [TIME]")
                budget = start_budget(start, minutes=120)
                marker = time_marker(budget, observed, ascii_only=True)["marker"]
                self.assertEqual(marker["text"], f"[AP] [{expected}] [TIME]")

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

    def test_timed_heartbeat_never_emits_at_or_after_deadline(self):
        deadline = "2026-12-04T17:02:00+01:00"
        before = self.due("2026-12-04T16:01:59.999999Z", deadline_at=deadline)
        self.assertEqual(before["state"], "DUE")
        for now in ("2026-12-04T16:02:00Z", "2026-12-04T16:02:00.000001Z"):
            with self.subTest(now=now):
                result = self.due(now, deadline_at=deadline)
                self.assertEqual(result["state"], "TIME_END")
                self.assertIsNone(result["marker"])
                self.assertEqual(result["lastObservedAt"], timestamp(now)["observedAt"])
        self.assertEqual(self.due("2026-12-04T16:02:00Z")["state"], "DUE")

    def test_timed_heartbeat_does_not_infer_deadline_from_unknown_clock(self):
        deadline = "2026-12-04T16:02:00Z"
        self.assertEqual(self.due(None, deadline_at=deadline)["state"], "TIME_UNKNOWN")
        self.assertEqual(self.due("2026-12-04T15:59:59Z", deadline_at=deadline)["state"],
                         "CLOCK_REGRESSED")
        for invalid in ("2026-12-04T16:00:00Z", "2026-12-04T16:02:00"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.due(None, deadline_at=invalid)


class MessagePrefixValidationTests(unittest.TestCase):
    def test_bad_labels_never_become_observed_clock_fields(self):
        from autopilot.live_clock import message_prefix
        for value in (None, "", 42, "[OK]", "2026-12-05 10:00:00",
                      "2026-12-05T10:00:00+00:60", "2026-02-31T10:00:00+01:00",
                      "2026-12-05T10:00:00+01:00\nsecond line"):
            with self.subTest(value=value):
                self.assertEqual(message_prefix(value), "🤖 [AP] [TIME_UNKNOWN]")
                self.assertEqual(message_prefix(value, ascii_only=True), "[AP] [TIME_UNKNOWN]")

    def test_valid_offset_keeps_the_observed_local_time(self):
        from autopilot.live_clock import message_prefix
        for value in ("2026-10-25T02:30:00+02:00", "2026-10-25T02:30:00+01:00"):
            with self.subTest(value=value):
                self.assertEqual(message_prefix(value), "🤖 [AP] [" + value + "]")


    def test_explicit_zone_with_historical_seconds_keeps_observed_local_time(self):
        from autopilot.live_clock import message_prefix
        stamp = timestamp("1900-01-01T12:00:00Z", zone="Europe/Paris")
        local = stamp["localTime"]
        self.assertEqual(local, "1900-01-01T12:09:21+00:09:21")
        self.assertEqual(message_prefix(local), "🤖 [AP] [" + local + "]")
        self.assertEqual(message_prefix(local, ascii_only=True), "[AP] [" + local + "]")
        for value in ("1900-01-01T12:09:21+00:09:60",
                      "1900-02-31T12:09:21+00:09:21",
                      "0001-01-01T00:00:00+00:00:01"):
            self.assertEqual(message_prefix(value), "🤖 [AP] [TIME_UNKNOWN]")


class PendingHeartbeatTests(unittest.TestCase):
    def heartbeat(self, now, **overrides):
        from autopilot.live_clock import heartbeat_due
        return heartbeat_due(**{
            "started_at": "2026-12-05T10:00:00Z",
            "last_emitted_at": "2026-12-05T10:00:00Z",
            "last_observed_at": "2026-12-05T10:01:00Z",
            "observed_at": now,
            "pending_emission_at": "2026-12-05T10:01:00Z",
            **overrides,
        })

    def test_unknown_delivery_preserves_observation_without_proposing_another_send(self):
        r = self.heartbeat("2026-12-05T10:03:00Z")
        self.assertEqual(r["state"], "DELIVERY_UNCONFIRMED")
        self.assertIsNone(r["marker"])
        self.assertEqual(r["lastObservedAt"], "2026-12-05T10:03:00+00:00")

    def test_resolved_delivery_and_deadline_keep_existing_behavior(self):
        self.assertEqual(self.heartbeat("2026-12-05T10:03:00Z",
                         pending_emission_at=None)["state"], "DUE")
        self.assertEqual(self.heartbeat("2026-12-05T10:03:00Z",
                         deadline_at="2026-12-05T10:03:00Z")["state"], "TIME_END")
        with self.assertRaises(ValueError):
            self.heartbeat("2026-12-05T10:03:00Z",
                           pending_emission_at="2026-12-05T10:02:00Z")


class PendingTimeMarkerTests(unittest.TestCase):
    def test_unconfirmed_timed_marker_waits_for_receipt(self):
        start = "2026-12-05T10:00:00Z"
        pending = "2026-12-05T10:01:00Z"
        now = "2026-12-05T10:03:00Z"
        budget = start_budget(start, minutes=5)
        first = time_marker(budget, pending)
        held = time_marker(first["budget"], now, pending_marker_at=pending)
        self.assertEqual(held["state"], "DELIVERY_UNCONFIRMED")
        self.assertIsNone(held["marker"])
        self.assertIsNone(held["lastConfirmedMarkerAt"])
        self.assertEqual(held["budget"]["lastObservedAt"], "2026-12-05T10:03:00+00:00")
        resolved = time_marker(held["budget"], now, last_marker_at=pending)
        self.assertEqual(resolved["marker"]["delivery"], "UNCONFIRMED")

    def test_pending_marker_does_not_override_time_end_or_clock_pause(self):
        start = "2026-12-05T10:00:00Z"
        pending = "2026-12-05T10:01:00Z"
        first = time_marker(start_budget(start, minutes=2), pending)
        budget = first["budget"]
        for now, expected in ((None, "OBSERVE_CLOCK"),
                              ("2026-12-05T10:00:59Z", "CLOCK_REGRESSED"),
                              ("2026-12-05T10:02:00Z", "TIME_END")):
            with self.subTest(now=now):
                result = time_marker(budget, now, pending_marker_at=pending)
                self.assertEqual(result["state"], expected)
                self.assertIsNone(result["marker"])
        with self.assertRaises(ValueError):
            time_marker(budget, pending, pending_marker_at="2026-12-05T10:01:01Z")
