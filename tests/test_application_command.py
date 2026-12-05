"""APAPP/1 binding and receipt tests. No network or real dispatch."""
import unittest
from copy import deepcopy
from autopilot import application_registry as app
from test_application_registry import observation, grant, NOW

KEY="health-check-1"
LATER="2026-12-04T20:01:01Z"
class ApplicationCommandTests(unittest.TestCase):
    def make(self,**kw):
        self.assertTrue(callable(getattr(app,"prepare_command",None)),"APAPP command helper missing")
        return app.prepare_command([observation()],grant(),**dict(dict(
            session="s1",observed_at=NOW,authenticated=True,operation_key=KEY,
            payload={},contract={"id":"health-v1","fields":{}}),**kw))
    def receipt(self,command,**kw):
        row={k:command[k] for k in ("applicationId","instanceId","transportId","session",
            "revision","protocolVersion","capability","scope","operation","contract",
            "operationKey","commandId","payloadSha256")}
        row.update(status="SUCCESS",evidenceId="remote-receipt-1",observedAt=LATER)
        row.update(kw);return row
    def verify(self,c,r,**kw):
        return app.verify_receipt(c,r,**dict(dict(authenticated=True,
             independent_readback=True,readback_evidence="independent-1",observed_at=LATER),**kw))
    def test_exact_ready_command_and_deterministic_identity(self):
        c=self.make()
        self.assertEqual(c["status"],"HANDOFF_READY")
        self.assertEqual(c,self.make())
        self.assertEqual(len(c["commandId"]),64)
        self.assertNotEqual(c["commandId"],self.make(operation_key="health-check-2")["commandId"])
    def test_unknown_payload_and_wrong_contract_rejected(self):
        for kw in (dict(payload={"shell":"not allowed"}),dict(contract={"id":"other","fields":{}}),
                   dict(payload={"token":"not allowed"}),dict(operation_key="")):
            with self.assertRaises(ValueError):self.make(**kw)
    def test_auth_and_expiry_rechecked_not_reused_ready(self):
        for kw in (dict(authenticated=False),dict(observed_at=None),
                   dict(observed_at="2026-12-04T20:04:00Z")):
            self.assertEqual(self.make(**kw)["status"],"BLOCKED")
    def test_success_requires_independent_receipt_and_readback(self):
        c=self.make();r=self.receipt(c)
        self.assertEqual(self.verify(c,r)["status"],"VERIFIED")
        for kw in (dict(authenticated=False),dict(independent_readback=False),
                   dict(readback_evidence="remote-receipt-1"),dict(readback_evidence="")):
            self.assertNotEqual(self.verify(c,r,**kw)["status"],"VERIFIED")
    def test_unknown_and_mismatched_receipt_never_replay(self):
        c=self.make()
        self.assertEqual(self.verify(c,self.receipt(c,status="UNKNOWN"))["status"],"RECONCILE")
        for kw in (dict(instanceId="other"),dict(operationKey="another"),dict(revision=2),
                   dict(payloadSha256="a"*64),dict(commandId="a"*64),
                   dict(observedAt="2026-12-04T20:00:00Z")):
            self.assertNotEqual(self.verify(c,self.receipt(c,**kw))["status"],"VERIFIED")
    def test_inputs_not_mutated_and_tamper_rejected(self):
        c=self.make();r=self.receipt(c);before=deepcopy((c,r))
        self.verify(c,r);self.assertEqual((c,r),before)
        changed=deepcopy(c);changed["payload"]={"extra":1}
        with self.assertRaises(ValueError):self.verify(changed,r)
    def test_future_receipt_rejected(self):
        c=self.make()
        self.assertNotEqual(self.verify(c,self.receipt(c,observedAt="2026-12-04T20:02:00Z"))["status"],"VERIFIED")
