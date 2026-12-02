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
