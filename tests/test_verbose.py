import unittest
from autopilot.verbose import operation_event, summarize_events
SHA="a"*40

class VerboseTests(unittest.TestCase):
    def event(self, **kw):
        return operation_event(**{"sequence":1,"goal_id":"G1","task_id":"T1",
            "integration":"GitHub","operation":"fetch_file","status":"SUCCESS",
            "verified_units":2,"target_units":24,"evidence":["blob readback"],
            "commit_sha":SHA,"next_operation":"inspect diff",**kw})

    def test_event_has_real_progress_and_next_step(self):
        e=self.event()
        self.assertEqual(e["progress"],"2/24")
        self.assertEqual(e["nextOperation"],"inspect diff")
        self.assertEqual(e["commitSha"],SHA)

    def test_over_target_is_not_clamped(self):
        self.assertEqual(self.event(verified_units=25)["progress"],"25/24")

    def test_success_requires_evidence(self):
        with self.assertRaises(ValueError):
            self.event(evidence=[])

    def test_unavailable_integration_not_success(self):
        e=self.event(status="SKIPPED",evidence=["not needed"],commit_sha=None)
        self.assertEqual(e["status"],"SKIPPED")
        self.assertIsNone(e["commitSha"])

    def test_invalid_status_or_counter(self):
        for kw in (dict(status="FAKE"),dict(verified_units=True),dict(target_units=0),dict(sequence=0)):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.event(**kw)

    def test_event_copies_evidence(self):
        evidence=["readback"]
        e=self.event(evidence=evidence)
        evidence.append("extra")
        self.assertEqual(e["evidence"],["readback"])

    def test_summary_does_not_count_operations_as_tasks(self):
        a=self.event()
        b=self.event(sequence=2,operation="check_ci")
        s=summarize_events([a,b])
        self.assertEqual(s["operations"],2)
        self.assertEqual(s["verifiedUnits"],2)
        self.assertEqual(s["targetUnits"],24)

    def test_out_of_order_or_decreasing_progress_rejected(self):
        a=self.event()
        for b in (self.event(),self.event(sequence=2,verified_units=1)):
            with self.assertRaises(ValueError):
                summarize_events([a,b])


class DebugReportingTests(unittest.TestCase):
    def test_default_and_independent_overrides(self):
        from autopilot.verbose import reporting_levels
        self.assertEqual(reporting_levels(),{"verbose":4,"debug":4})
        self.assertEqual(reporting_levels(verbose=0),{"verbose":0,"debug":4})
        self.assertEqual(reporting_levels(debug=1),{"verbose":4,"debug":1})
        for v in (True,"3",-1,5):
            with self.subTest(v=v),self.assertRaises(ValueError):
                reporting_levels(debug=v)

    def event(self, **kw):
        from autopilot.verbose import debug_event
        return debug_event(**{"sequence":1,"stage":"WRITE","status":"FAILURE",
            "code":"CONFLICT","attempted":True,"attempt":2,**kw})

    def test_observed_write_failure_and_evidence(self):
        e=self.event(commit_sha=SHA,run_id=123,elapsed_ms=450)
        self.assertEqual(e["attempt"],2)
        self.assertEqual(e["code"],"CONFLICT")
        self.assertEqual(e["commitSha"],SHA)
        self.assertEqual(e["elapsedMs"],450)

    def test_unknown_attempt_is_not_a_failure(self):
        e=self.event(attempted=False,attempt=None,status="UNKNOWN",
                     code="NOT_ATTEMPTED")
        self.assertIsNone(e["attempt"])
        self.assertFalse(e["attempted"])
        for kw in ({"attempted":False},{"attempted":False,"attempt":None},
                   {"attempt":True},{"code":"NOT_ATTEMPTED"},
                   {"attempted":False,"attempt":None,"status":"UNKNOWN","elapsed_ms":1}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.event(**kw)

    def test_raw_remote_payload_not_accepted_as_code(self):
        for kw in ({"code":"Authorization: secret"},{"stage":"https://host/?token=secret"},
                   {"commit_sha":"private data"},{"run_id":"123"},{"elapsed_ms":-1}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.event(**kw)

    def test_no_invented_timing(self):
        self.assertIsNone(self.event()["elapsedMs"])


class TextPaletteTests(unittest.TestCase):
    def test_every_event_has_ascii_fallback(self):
        from autopilot.verbose import status_marker, STATUSES
        for status in STATUSES:
            with self.subTest(status=status):
                marker = status_marker(status, ascii_only=True)
                self.assertTrue(marker.isascii())
                self.assertRegex(marker, r"^\[[A-Z_]+\]$")

    def test_success_failure_and_unknown_are_distinct(self):
        from autopilot.verbose import status_marker
        self.assertEqual(status_marker("SUCCESS", ascii_only=True), "[OK]")
        self.assertEqual(status_marker("FAILURE", ascii_only=True), "[ERR]")
        self.assertEqual(status_marker("UNKNOWN", ascii_only=True), "[UNKNOWN]")
        self.assertEqual(status_marker("BLOCKED", ascii_only=True), "[BLOCKED]")
        self.assertEqual(status_marker("WAITING", ascii_only=True), "[WAIT]")
        self.assertEqual(status_marker("RETRY", ascii_only=True), "[RETRY]")
        self.assertEqual(status_marker("SUCCESS"), "✅")

    def test_invalid_status_and_render_mode_rejected(self):
        from autopilot.verbose import status_marker
        for status, mode in (("invented", True), ("SUCCESS", 1), ([], True)):
            with self.subTest(status=status, mode=mode), self.assertRaises(ValueError):
                status_marker(status, ascii_only=mode)

class MobileReportTests(unittest.TestCase):
    event = VerboseTests.event
    def batches(self, events, **kwargs):
        from autopilot.verbose import presentation_batches
        return presentation_batches(events, **kwargs)

    def test_mobile_groups_adjacent_observed_reads_only(self):
        rows=[self.event(sequence=i,operation="fetch_file") for i in range(1,5)]
        p=self.batches(rows,verbose=1)
        self.assertEqual(p["batches"],[{"kind":"READ_BATCH","sequences":[1,2,3,4]}])
        self.assertEqual(p["summary"],summarize_events(rows))

    def test_full_verbose_retains_every_event(self):
        rows=[self.event(sequence=i) for i in range(1,4)]
        self.assertEqual(self.batches(rows,verbose=3)["batches"],
            [{"kind":"EVENT","sequences":[i]} for i in range(1,4)])

    def test_failure_and_progress_flush_pending_reads(self):
        rows=[self.event(sequence=1),self.event(sequence=2),
              self.event(sequence=3,status="FAILURE"),
              self.event(sequence=4,verified_units=3),self.event(sequence=5,verified_units=3)]
        self.assertEqual(self.batches(rows,verbose=1)["batches"],
            [{"kind":"READ_BATCH","sequences":[1,2]},
             {"kind":"EVENT","sequences":[3]},
             {"kind":"EVENT","sequences":[4]},
             {"kind":"EVENT","sequences":[5]}])

    def test_unknown_operations_writes_and_checkpoints_are_never_hidden(self):
        rows=[self.event(sequence=1),self.event(sequence=2,operation="write_file"),
              self.event(sequence=3),self.event(sequence=4,operation="unknown_read"),
              self.event(sequence=5),self.event(sequence=6)]
        self.assertEqual(self.batches(rows,verbose=1,checkpoint_sequences=[5])["batches"],
            [{"kind":"EVENT","sequences":[i]} for i in range(1,7)])

    def test_grouping_does_not_change_ledger_or_levels(self):
        from copy import deepcopy
        rows=[self.event(sequence=i,status="CACHE_HIT") for i in range(1,4)]
        original=deepcopy(rows)
        p=self.batches(rows,verbose=1,debug=3,max_batch=2)
        self.assertEqual(rows,original)
        self.assertEqual(p["levels"],{"verbose":1,"debug":3})
        self.assertEqual(p["batches"],[{"kind":"READ_BATCH","sequences":[1,2]},
                                       {"kind":"EVENT","sequences":[3]}])

    def test_reject_invalid_batch_settings(self):
        rows=[self.event()]
        for kwargs in ({"max_batch":True},{"max_batch":0},{"checkpoint_sequences":[99]},
                       {"checkpoint_sequences":[1,1]},{"checkpoint_sequences":"1"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.batches(rows,verbose=1,**kwargs)

class MaximumReportingTests(unittest.TestCase):
    def test_all_levels_and_independent_overrides(self):
        from autopilot.verbose import reporting_levels
        for verbose in range(5):
            for debug in range(5):
                self.assertEqual(reporting_levels(verbose=verbose,debug=debug),
                                 {"verbose":verbose,"debug":debug})

    def test_every_event_remains_separate_at_level_four(self):
        from autopilot.verbose import presentation_batches
        events=[VerboseTests().event(sequence=i) for i in range(1,5)]
        self.assertEqual(presentation_batches(events,verbose=4,debug=4)["batches"],
                         [{"kind":"EVENT","sequences":[i]} for i in range(1,5)])

    def test_robot_prefix_for_every_status_and_ascii_fallback(self):
        from autopilot.verbose import message_marker, STATUSES, status_marker
        for status in STATUSES:
            self.assertEqual(message_marker(status), "🤖 [AP] [TIME_UNKNOWN] "+status_marker(status, ascii_only=True))
            self.assertEqual(message_marker(status,ascii_only=True),
                             "[AP] [TIME_UNKNOWN] "+status_marker(status,ascii_only=True))

    def test_robot_prefix_for_nonstatus_messages(self):
        from autopilot.verbose import message_marker
        self.assertEqual(message_marker(),"🤖 [AP] [TIME_UNKNOWN]")
        self.assertEqual(message_marker(ascii_only=True),"[AP] [TIME_UNKNOWN]")

    def test_generic_messages_use_fresh_observation_or_declared_unknown(self):
        from autopilot.verbose import message_marker
        self.assertEqual(message_marker("STARTED", observed_at="2026-07-01T10:00:00Z"),
                         "🤖 [AP] [2026-07-01T12:00:00+02:00] [START]")
        self.assertEqual(message_marker(observed_at="2026-12-05T03:12:34Z", ascii_only=True),
                         "[AP] [2026-12-05T04:12:34+01:00]")
        for invalid in ("2026-12-05T03:12:34", "not a clock", 42, "9999-12-31T23:59:59Z"):
            with self.subTest(invalid=invalid):
                self.assertEqual(message_marker("SUCCESS", observed_at=invalid),
                                 "🤖 [AP] [TIME_UNKNOWN] [OK]")

    def test_debug_four_renders_only_validated_structured_evidence(self):
        from autopilot.verbose import debug_event, diagnostic_message
        event=debug_event(sequence=1,stage="WRITE",status="FAILURE",code="CONFLICT",
                          attempted=True,attempt=2,commit_sha=SHA,elapsed_ms=450)
        message=diagnostic_message(event,debug=4)
        for value in ("🤖","WRITE","FAILURE","CONFLICT","attempt=2",SHA,"elapsedMs=450","sequence=1"):
            self.assertIn(value,message)
        self.assertNotIn("secret",diagnostic_message(dict(event,raw="secret"),debug=4))
        with self.assertRaises(ValueError):
            diagnostic_message(dict(event,code="secret"),debug=4)

    def test_unknown_diagnostic_is_not_a_measured_attempt(self):
        from autopilot.verbose import debug_event, diagnostic_message
        event=debug_event(sequence=2,stage="INITIALIZATION",status="UNKNOWN",
                          code="NOT_ATTEMPTED",attempted=False)
        message=diagnostic_message(event,debug=4)
        self.assertIn("attempt=UNKNOWN",message)
        self.assertIn("elapsedMs=UNKNOWN",message)
        self.assertIn("attempted=false",message)
        self.assertTrue(diagnostic_message(event,debug=4,ascii_only=True).startswith("[AP]"))


class MandatoryTimestampTests(unittest.TestCase):
    def test_diagnostic_timestamp_at_every_level(self):
        from autopilot.verbose import debug_event, diagnostic_message
        for level in range(5):
            for ascii_only in (False, True):
                for observed, expected in ((None, "TIME_UNKNOWN"),
                        ("2026-07-01T11:00:00Z", "2026-07-01T13:00:00+02:00"),
                        ("2026-12-04T22:21:22Z", "2026-12-04T23:21:22+01:00")):
                    with self.subTest(level=level, ascii=ascii_only, observed=observed):
                        event=debug_event(sequence=1,stage="READ",status="SUCCESS",
                            code="OBSERVED",attempted=True,attempt=1,observed_at=observed)
                        prefix="[AP]" if ascii_only else "🤖 [AP]"
                        self.assertTrue(diagnostic_message(event,debug=level,ascii_only=ascii_only,
                                                           emitted_at=observed)
                                        .startswith(prefix+" ["+expected+"]"))

    def test_invalid_ascii_preference_still_rejected(self):
        from autopilot.verbose import debug_event, diagnostic_message
        event=debug_event(sequence=1,stage="READ",status="SUCCESS",code="OBSERVED",attempted=True,attempt=1)
        for value in (1,"yes",None):
            with self.subTest(value=value),self.assertRaises(ValueError):
                diagnostic_message(event,ascii_only=value)

    def test_delayed_diagnostic_keeps_event_time_out_of_prefix(self):
        from autopilot.verbose import debug_event, diagnostic_message
        event = debug_event(sequence=1, stage="READ", status="SUCCESS", code="OBSERVED",
                            attempted=True, attempt=1, observed_at="2026-10-25T00:30:00Z")
        delayed = diagnostic_message(event, debug=4, emitted_at="2026-10-25T01:30:00Z")
        self.assertTrue(delayed.startswith("🤖 [AP] [2026-10-25T02:30:00+01:00]"))
        self.assertIn("observedAt=2026-10-25T00:30:00+00:00", delayed)
        self.assertIn("localTime=2026-10-25T02:30:00+02:00", delayed)
        self.assertTrue(diagnostic_message(event, debug=0).startswith("🤖 [AP] [TIME_UNKNOWN]"))
        self.assertTrue(diagnostic_message(event, debug=0, emitted_at="bad").startswith(
            "🤖 [AP] [TIME_UNKNOWN]"))
        with self.assertRaises(ValueError):
            diagnostic_message(dict(event, observedAt="bad"), emitted_at="bad")
