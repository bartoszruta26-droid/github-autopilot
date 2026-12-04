"""AP-038 bounded event correlation and polling fallback. No real WebSocket."""
import unittest
from copy import deepcopy
from autopilot import application_events as events
from test_application_handoff_recovery import make

NOW="2026-12-04T20:01:01Z"
NEXT="2026-12-04T20:01:02Z"
AFTER="2026-12-04T20:10:00Z"

class EventStreamTests(unittest.TestCase):
    def setUp(self):
        self.command=make()
    def start(self,**kw):
        args=dict(stream_id="stream-1",protocol="APAPP-EVENT/1",authenticated=True,
                  authorized=True,observed_at=NOW)
        args.update(kw)
        return events.start_stream(self.command,**args)
    def event(self,seq=1,**kw):
        row={k:self.command[k] for k in ("applicationId","instanceId","transportId","session",
            "commandId","handoffSha256","operationKey")}
        row.update(protocol="APAPP-EVENT/1",streamId="stream-1",sequence=seq,
                   kind="RUNNING",observedAt=NEXT,evidenceId="event-"+str(seq))
        row.update(kw)
        return row
    def accept(self,state,row=None,**kw):
        args=dict(authenticated=True,authorized=True,observed_at=NEXT)
        args.update(kw)
        return events.observe_event(state,self.command,row or self.event(),**args)
    def test_negotiation_requires_identity_clock_and_protocol(self):
        self.assertEqual(self.start()["state"],"OPEN")
        for kw in (dict(authenticated=False),dict(authorized=False),dict(observed_at=None),
                   dict(protocol="unknown"),dict(observed_at=AFTER)):
            self.assertEqual(self.start(**kw)["state"],"BLOCKED")
    def test_ordered_events_and_exact_duplicate(self):
        state=self.start();before=deepcopy(state)
        a=self.accept(state)
        self.assertEqual(a["action"],"OBSERVED")
        self.assertEqual(a["state"]["sequence"],1)
        self.assertEqual(state,before)
        self.assertEqual(self.accept(a["state"])["action"],"DUPLICATE")
        b=self.accept(a["state"],self.event(2,kind="SUCCESS"))
        self.assertEqual(b["action"],"POLL_VERIFY")
        self.assertFalse(b["remoteEffectVerified"])
    def test_gap_and_conflicting_replay_require_poll(self):
        state=self.start()
        gap=self.accept(state,self.event(2))
        self.assertEqual(gap["action"],"POLL_RECONCILE")
        self.assertEqual(gap["state"]["sequence"],0)
        self.assertEqual(self.accept(gap["state"])["action"],"POLL_RECONCILE")
        a=self.accept(state)["state"]
        self.assertEqual(self.accept(a,self.event(kind="FAILED"))["action"],"POLL_RECONCILE")
    def test_wrong_identity_and_auth_do_not_advance(self):
        s=self.start()
        for row in (self.event(streamId="other"),self.event(commandId="a"*64),
                    self.event(instanceId="other"),self.event(handoffSha256="b"*64)):
            self.assertEqual(self.accept(s,row)["action"],"POLL_RECONCILE")
        for kw in (dict(authenticated=False),dict(authorized=False),dict(observed_at=None)):
            self.assertEqual(self.accept(s,**kw)["action"],"BLOCKED")
    def test_future_and_regressing_event_clock(self):
        s=self.start()
        for t in (AFTER,"2026-12-04T19:59:00Z"):
            self.assertEqual(self.accept(s,self.event(observedAt=t))["action"],"POLL_RECONCILE")
    def test_terminal_hint_never_verifies_or_reopens(self):
        s=self.start()
        a=self.accept(s,self.event(kind="SUCCESS"))
        self.assertEqual(a["state"]["state"],"POLL")
        self.assertFalse(a["remoteEffectVerified"])
        self.assertEqual(self.accept(a["state"],self.event(2))["action"],"POLL_RECONCILE")
    def test_malformed_and_oversized_metadata_rejected(self):
        s=self.start()
        for row in (self.event(sequence=True),self.event(sequence=0),self.event(evidenceId="x"*257),
                    self.event(kind="EXECUTE"),self.event(payload={"secret":"invalid field"})):
            with self.assertRaises(ValueError):self.accept(s,row)
    def test_disconnect_preserves_cursor_no_auto_retry(self):
        s=self.accept(self.start())["state"]
        r=events.disconnect(s,self.command,authenticated=True,authorized=True)
        self.assertEqual(r["action"],"POLL_RECONCILE")
        self.assertEqual(r["state"]["sequence"],1)
        self.assertFalse(r["dispatchAuthorized"])
        self.assertEqual(self.accept(r["state"],self.event(2))["action"],"POLL_RECONCILE")
