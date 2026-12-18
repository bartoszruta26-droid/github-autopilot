import unittest
from datetime import datetime, timedelta, timezone
from autopilot.circuit_breaker import inspect_breaker


class CircuitBreakerTests(unittest.TestCase):
    def call(self, sec=0, **kw):
        base = datetime(2026,12,5,16,tzinfo=timezone.utc)
        return inspect_breaker(**{"session_id":"s","provider":"GitHub",
            "scope_id":"owner/repo:read","authorized":True,
            "observed_at":(base+timedelta(seconds=sec)).isoformat(),**kw})

    def test_three_distinct_failures_and_safe_probe(self):
        row = None
        for n in range(3):
            result = self.call(n,snapshot=row,event="TRANSIENT",event_id=str(n))
            row = result["snapshot"]
        self.assertEqual(result["action"],"ISOLATE_PROVIDER")
        self.assertEqual(self.call(61,snapshot=row)["action"],"WAIT_RETRY_AFTER")
        self.assertEqual(self.call(62,snapshot=row)["action"],"SAFE_READ_PROBE")
        with self.assertRaises(ValueError):
            self.call(62,snapshot=row,event="SUCCESS",event_id="new")
        result = self.call(62,snapshot=row,event="SUCCESS",event_id="new",probe=True)
        self.assertEqual(result["snapshot"]["failures"],0)
        self.assertEqual(result["snapshot"]["state"],"CLOSED")

    def test_same_receipt_not_counted_twice(self):
        row = self.call(event="TIMEOUT",event_id="a")["snapshot"]
        self.assertEqual(self.call(10,snapshot=row,event="TIMEOUT",event_id="a")["snapshot"]["failures"],1)

    def test_embargo_and_missing_retry_after(self):
        row = self.call(event="RATE_LIMIT",event_id="a",retry_after_seconds=90)["snapshot"]
        self.assertEqual(self.call(89,snapshot=row)["action"],"WAIT_RETRY_AFTER")
        self.assertEqual(self.call(90,snapshot=row)["action"],"SAFE_READ_PROBE")
        row = self.call(event="RATE_LIMIT",event_id="b")["snapshot"]
        self.assertEqual(self.call(90,snapshot=row)["action"],"OBSERVE_RETRY_AFTER")

    def test_denial_during_rate_limit_blocks_future_probes(self):
        for delay in (None, 10):
            with self.subTest(delay=delay):
                prior = self.call(event="RATE_LIMIT", event_id="limit",
                                  retry_after_seconds=delay)["snapshot"]
                result = self.call(1, snapshot=prior, event="ACCESS_DENIED", event_id="denial")
                self.assertEqual(result["action"], "REVIEW_AUTHORIZATION")
                self.assertEqual(result["snapshot"]["seenEventIds"], ["limit", "denial"])
                self.assertEqual(prior["seenEventIds"], ["limit"])
                self.assertEqual(self.call(11, snapshot=result["snapshot"])["action"],
                                 "REVIEW_AUTHORIZATION")

    def test_full_history_retains_denial_and_stays_within_capacity(self):
        from unittest.mock import patch
        with patch("autopilot.circuit_breaker._MAX_EVENTS", 1):
            prior = self.call(event="TIMEOUT", event_id="first")["snapshot"]
            denied = self.call(1, snapshot=prior, event="ACCESS_DENIED", event_id="last")
            self.assertEqual(denied["snapshot"]["seenEventIds"], ["last"])
            self.assertEqual(self.call(2, snapshot=denied["snapshot"])["action"],
                             "REVIEW_AUTHORIZATION")

    def test_denial_scope_clock_and_authorization(self):
        row = self.call(event="ACCESS_DENIED",event_id="a")["snapshot"]
        self.assertEqual(self.call(100,snapshot=row)["action"],"REVIEW_AUTHORIZATION")
        with self.assertRaises(ValueError):
            self.call(snapshot=row,provider="Replit")
        with self.assertRaises(PermissionError):
            self.call(snapshot=row,authorized=False)
        self.assertEqual(self.call(-1,snapshot=row)["action"],"CLOCK_REGRESSED")
        self.assertEqual(self.call(snapshot=row,observed_at=None)["action"],"OBSERVE_CLOCK")


    def test_nonconsecutive_replay_and_snapshot_isolation(self):
        first = self.call(event="TIMEOUT",event_id="a")["snapshot"]
        second = self.call(1,snapshot=first,event="TIMEOUT",event_id="b")["snapshot"]
        self.assertEqual(first["seenEventIds"],["a"])
        self.assertEqual(second["seenEventIds"],["a","b"])
        replay = self.call(2,snapshot=second,event="TIMEOUT",event_id="a")["snapshot"]
        self.assertEqual(replay["failures"],2)
        self.assertEqual(replay["seenEventIds"],["a","b"])

    def test_clock_fallback_snapshot_keeps_independent_replay_history(self):
        for clock, action in ((None, "OBSERVE_CLOCK"),
                              ("2026-12-05T15:59:59+00:00", "CLOCK_REGRESSED")):
            with self.subTest(action=action):
                checkpoint = self.call(event="TIMEOUT", event_id="receipt")["snapshot"]
                result = self.call(snapshot=checkpoint, observed_at=clock)
                self.assertEqual(result["action"], action)
                self.assertEqual(result["snapshot"], checkpoint)
                result["snapshot"]["seenEventIds"].clear()
                self.assertEqual(checkpoint["seenEventIds"], ["receipt"])
                replay = self.call(1, snapshot=checkpoint, event="TIMEOUT", event_id="receipt")
                self.assertEqual(replay["snapshot"]["failures"], 1)

    def test_failed_probe_after_rate_limit_reopens_with_fresh_backoff(self):
        for event in ("TRANSIENT","TIMEOUT"):
            with self.subTest(event=event):
                row=self.call(event="RATE_LIMIT",event_id="limit",
                              retry_after_seconds=10)["snapshot"]
                result=self.call(10,snapshot=row,event=event,event_id="probe",
                                 probe=True)
                self.assertEqual(result["action"],"ISOLATE_PROVIDER")
                row=result["snapshot"]
                self.assertEqual(row["failures"],2)
                self.assertEqual(self.call(69,snapshot=row)["action"],
                                 "WAIT_RETRY_AFTER")
                self.assertEqual(self.call(70,snapshot=row)["action"],
                                 "SAFE_READ_PROBE")
                self.assertEqual(self.call(70,snapshot=row,event="SUCCESS",
                                           event_id="success",probe=True)["snapshot"]["state"],
                                 "CLOSED")

    def test_unrepresentable_retry_instant_keeps_provider_embargoed(self):
        for event, previous_failures, delay in (
            ("RATE_LIMIT", 0, 60),
            ("TIMEOUT", 2, None),
        ):
            with self.subTest(event=event):
                snapshot = None
                for index in range(previous_failures):
                    snapshot = self.call(index, snapshot=snapshot, event="TIMEOUT",
                                         event_id=f"previous-{index}")["snapshot"]
                result = self.call(
                    snapshot=snapshot, observed_at="9999-12-31T23:59:50Z",
                    event=event, event_id="boundary", retry_after_seconds=delay,
                )
                self.assertEqual(result["action"], "OBSERVE_RETRY_AFTER")
                self.assertEqual(result["snapshot"]["state"], "EMBARGO_UNKNOWN")
                self.assertIsNone(result["snapshot"]["retryAt"])
                self.assertEqual(result["snapshot"]["seenEventIds"][-1], "boundary")
                later = self.call(snapshot=result["snapshot"],
                                  observed_at="9999-12-31T23:59:59Z")
                self.assertEqual(later["action"], "OBSERVE_RETRY_AFTER")
