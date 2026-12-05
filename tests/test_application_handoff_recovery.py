"""AP-029/036: retain operation identity and never replay uncertain effects."""
import unittest
from copy import deepcopy
from autopilot import application_registry as app
from test_application_registry import observation, grant, NOW

def make(**kw):
    return app.prepare_command([observation()],grant(),**dict(dict(
        session="s1",observed_at=NOW,authenticated=True,operation_key="health-1",
        payload={},contract={"id":"health-v1","fields":{}}),**kw))

class HandoffRecoveryTests(unittest.TestCase):
    def decision(self,prior,new,**kw):
        self.assertTrue(callable(getattr(app,"handoff_recovery_decision",None)),"Recovery guard missing")
        return app.handoff_recovery_decision(prior,new,**dict(dict(
            effect="UNKNOWN",executor_stopped=False,authenticated=True),**kw))
    def test_unknown_effect_never_replay_with_fresh_discovery(self):
        old=make();new=make(observed_at="2026-12-04T20:01:02Z")
        self.assertEqual(self.decision(old,new),"RECONCILE")
        self.assertEqual(self.decision(old,new,effect="PRESENT"),"VERIFY_EXISTING")
    def test_absence_requires_independent_stopped_executor(self):
        c=make()
        self.assertEqual(self.decision(c,c,effect="ABSENT"),"RECONCILE")
        self.assertEqual(self.decision(c,c,effect="ABSENT",executor_stopped=True),"RETRY_CANDIDATE")
        self.assertEqual(self.decision(c,c,effect="ABSENT",executor_stopped=True,authenticated=False),"BLOCKED")
    def test_operation_identity_cannot_change(self):
        c=make();other=make(operation_key="new-key")
        self.assertEqual(self.decision(c,other),"IDENTITY_CONFLICT")
        diff=make(payload={"n":1},contract={"id":"health-v1","fields":{"n":"integer"}})
        self.assertEqual(self.decision(c,diff),"IDENTITY_CONFLICT")
    def test_unavailable_new_grant_blocks_retry(self):
        old=make();new=make(authenticated=False)
        self.assertEqual(self.decision(old,new,effect="ABSENT",executor_stopped=True),"BLOCKED")
    def test_retained_handoff_interval_integrity(self):
        c=make()
        for field,value in (("expiresAt","2026-12-04T22:00:00Z"),
                            ("observedAt","2026-12-04T19:00:00Z"),
                            ("evidenceId","replaced"),("discoveryEvidenceId","replaced")):
            changed=deepcopy(c);changed[field]=value
            with self.assertRaises(ValueError):self.decision(changed,c)
    def test_typed_payload_limits(self):
        for value in (True,2**31,{}):
            with self.assertRaises(ValueError):
                make(payload={"n":value},contract={"id":"health-v1","fields":{"n":"integer"}})
        self.assertEqual(make(payload={"n":0},contract={"id":"health-v1","fields":{"n":"integer"}})["status"],"HANDOFF_READY")
        with self.assertRaises(ValueError):
            make(payload={"label":"x"*1025},contract={"id":"health-v1","fields":{"label":"string"}})

    def test_digest_separate_from_stable_command_id(self):
        old=make();new=make(observed_at="2026-12-04T20:01:02Z")
        self.assertEqual(old["commandId"],new["commandId"])
        self.assertNotEqual(old["handoffSha256"],new["handoffSha256"])
        self.assertEqual(self.decision(new,old,effect="ABSENT",executor_stopped=True),"BLOCKED")
    def test_explicit_boolean_observation_and_known_effect_required(self):
        c=make()
        for kwargs in ({"effect":"MAYBE"},{"authenticated":1},{"executor_stopped":1}):
            with self.assertRaises(ValueError):self.decision(c,c,**kwargs)

    def test_retained_handoff_cannot_bypass_scalar_bounds_by_rehashing(self):
        for value in (2**31,-2**31-1,"x"*1025,"bad\ncontrol"):
            with self.subTest(value_type=type(value).__name__):
                c=make(payload={"n":0},contract={"id":"health-v1","fields":{"n":"integer"}})
                c["payload"]={"n":value}
                c["payloadSha256"]=app._hash(c["payload"])
                c["commandId"]=app._command_id(c)
                c["handoffSha256"]=app._hash({k:v for k,v in c.items() if k!="handoffSha256"})
                with self.assertRaises(ValueError):
                    self.decision(c,c)
