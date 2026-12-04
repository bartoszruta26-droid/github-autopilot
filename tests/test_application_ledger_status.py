"""AP-036 status queries retain original operation identity; never release it."""
from pathlib import Path
import tempfile
import unittest
from autopilot.application_ledger import ApplicationLedger
from test_application_handoff_recovery import make
import test_application_command as command_tests

NOW="2026-12-04T20:01:01Z"
AFTER="2026-12-04T20:10:00Z"

class LedgerStatusTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"ledger.sqlite"
        self.store=ApplicationLedger(self.path)
        self.command=make()
    def status(self,c=None,**kw):
        args=dict(authorized=True,authenticated=True,observed_at=AFTER)
        args.update(kw)
        return self.store.status(c or self.command,**args)
    def reserve(self):
        return self.store.reserve(self.command,authorized=True,authenticated=True,observed_at=NOW)
    def test_missing_is_not_absence_proof(self):
        r=self.status()
        self.assertEqual(r["status"],"NOT_RECORDED")
        self.assertFalse(r["remoteEffectVerified"])
        self.assertFalse(r["dispatchAuthorized"])
    def test_reserved_after_expiry_and_restart(self):
        self.reserve()
        self.store=ApplicationLedger(self.path)
        r=self.status()
        self.assertEqual(r["status"],"RECONCILE")
        self.assertEqual(r["localState"],"RESERVED")
        self.assertNotIn("payload",r)
        self.assertFalse(r["dispatchAuthorized"])
    def test_changed_handoff_or_operation_conflicts(self):
        self.reserve()
        new=make(observed_at=NOW)
        self.assertEqual(self.status(new)["status"],"IDENTITY_CONFLICT")
        changed=make(payload={"n":1},contract={"id":"health-v1","fields":{"n":"integer"}})
        self.assertEqual(self.status(changed)["status"],"IDENTITY_CONFLICT")
    def test_status_requires_current_auth_and_clock(self):
        self.reserve()
        for kw in (dict(authorized=False),dict(authenticated=False),
                   dict(observed_at=None),dict(observed_at="2026-12-04T19:59:00Z")):
            r=self.status(**kw)
            self.assertEqual(r["status"],"BLOCKED")
            self.assertNotIn("localState",r)
    def test_verified_status_is_historical_not_live(self):
        self.reserve()
        receipt=command_tests.ApplicationCommandTests.receipt(self,self.command)
        self.assertEqual(self.store.record_verified(self.command,receipt,authorized=True,
            authenticated=True,independent_readback=True,readback_evidence="independent-1",
            observed_at=NOW)["status"],"VERIFIED")
        r=self.status()
        self.assertEqual(r["status"],"VERIFY_EXISTING")
        self.assertEqual(r["localState"],"VERIFIED")
        self.assertEqual(len(r["verificationSha256"]),64)
        self.assertFalse(r["remoteEffectVerified"])
        self.assertFalse(r["dispatchAuthorized"])
