"""AP-036/038 cross-component local evidence test, not remote execution."""
import json
from pathlib import Path
import tempfile
import unittest
from autopilot.application_ledger import ApplicationLedger
from autopilot import application_events as events
from autopilot.gateway_read_adapter import reserve_read
import test_application_gateway_read as gateway
import test_application_command as receipts

NOW=gateway.LATER
AFTER="2026-12-04T20:10:00Z"

class EventIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"ledger.sqlite"
        self.store=ApplicationLedger(self.path)
        self.command=gateway.command()
        self.auth=dict(authorized=True,authenticated=True,observed_at=NOW)
        self.plan_args=dict(self.auth,selected_server=gateway.SERVER,wait_seconds=5)
    def frame(self,seq=1,kind="SUCCESS"):
        row={k:self.command[k] for k in ("applicationId","instanceId","transportId",
             "session","commandId","handoffSha256","operationKey")}
        row.update(protocol=events.PROTOCOL,streamId="stream-1",sequence=seq,
                   kind=kind,observedAt=NOW,evidenceId="event-"+str(seq))
        return json.dumps(row).encode("utf-8")
    def test_terminal_frame_does_not_verify_reservation(self):
        self.assertEqual(reserve_read(self.store,self.command,**self.plan_args)["reservation"],"RESERVED")
        s=events.start_stream(self.command,stream_id="stream-1",protocol=events.PROTOCOL,**self.auth)
        r=events.observe_frame(s,self.command,self.frame(),**self.auth)
        self.assertEqual(r["action"],"POLL_VERIFY")
        self.assertFalse(r["remoteEffectVerified"])
        self.assertEqual(self.store.status(self.command,**self.auth)["localState"],"RESERVED")
        self.store=ApplicationLedger(self.path)
        self.assertEqual(reserve_read(self.store,self.command,**self.plan_args)["status"],"RECONCILE")
        receipt=receipts.ApplicationCommandTests.receipt(self,self.command)
        verified=self.store.record_verified(self.command,receipt,
                  independent_readback=True,readback_evidence="independent-1",**self.auth)
        self.assertEqual(verified["status"],"VERIFIED")
        state=self.store.status(self.command,**dict(self.auth,observed_at=AFTER))
        self.assertEqual(state["localState"],"VERIFIED")
        self.assertFalse(state["remoteEffectVerified"])
    def test_gap_and_disconnect_cannot_unlock_dispatch(self):
        reserve_read(self.store,self.command,**self.plan_args)
        s=events.start_stream(self.command,stream_id="stream-1",protocol=events.PROTOCOL,**self.auth)
        r=events.observe_frame(s,self.command,self.frame(2,"RUNNING"),**self.auth)
        self.assertEqual(r["action"],"POLL_RECONCILE")
        self.assertFalse(r["dispatchAuthorized"])
        d=events.disconnect(r["state"],self.command,authorized=True,authenticated=True)
        self.assertEqual(d["action"],"POLL_RECONCILE")
        self.assertEqual(self.store.status(self.command,**self.auth)["status"],"RECONCILE")
        self.assertEqual(reserve_read(self.store,self.command,**self.plan_args)["status"],"RECONCILE")
