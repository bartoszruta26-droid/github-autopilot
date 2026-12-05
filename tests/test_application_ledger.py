"""Local APAPP operation reservation and retained receipt, no remote effects."""
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest
from autopilot import application_ledger as ledger
from test_application_handoff_recovery import make
import test_application_command as command_tests

NOW="2026-12-04T20:01:01Z"
class ApplicationLedgerTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"operations.sqlite"
        self.store=ledger.ApplicationLedger(self.path)
        self.command=make()
    def reserve(self,store=None,command=None,**kw):
        return (store or self.store).reserve(command or self.command,**dict(dict(
            authorized=True,authenticated=True,observed_at=NOW),**kw))
    def receipt(self,**kw):
        return command_tests.ApplicationCommandTests.receipt(self,self.command,**kw)
    def verify(self,**kw):
        return self.store.record_verified(self.command,self.receipt(),**dict(dict(
            authorized=True,authenticated=True,independent_readback=True,
            readback_evidence="independent-1",observed_at=NOW),**kw))
    def test_reservation_survives_restart_and_no_replay(self):
        self.assertEqual(self.reserve()["status"],"RESERVED")
        self.assertEqual(self.reserve(ledger.ApplicationLedger(self.path))["status"],"RECONCILE")
    def test_same_operation_changed_command_refused(self):
        self.reserve()
        different=make(payload={"n":1},contract={"id":"health-v1","fields":{"n":"integer"}})
        self.assertEqual(self.reserve(command=different)["status"],"IDENTITY_CONFLICT")
    def test_expired_denied_and_future_not_reserved(self):
        for kw in (dict(authorized=False),dict(authenticated=False),
                   dict(observed_at="2026-12-04T20:04:00Z"),
                   dict(observed_at="2026-12-04T19:59:00Z")):
            self.assertEqual(self.reserve(**kw)["status"],"BLOCKED")
        self.assertEqual(self.reserve()["status"],"RESERVED")
    def test_receipt_requires_reservation_and_independent_readback(self):
        self.assertEqual(self.verify()["status"],"RECONCILE")
        self.reserve()
        self.assertEqual(self.verify(independent_readback=False)["status"],"RECONCILE")
        self.assertEqual(self.reserve()["status"],"RECONCILE")
        self.assertEqual(self.verify()["status"],"VERIFIED")
        self.assertEqual(self.reserve(ledger.ApplicationLedger(self.path))["status"],"VERIFY_EXISTING")
        self.assertEqual(self.verify()["status"],"VERIFIED")
        self.assertEqual(self.verify(readback_evidence="another-read")["status"],"RECONCILE")
    def test_refresh_not_original_receipt_identity(self):
        self.reserve()
        new=make(observed_at=NOW)
        self.assertEqual(self.reserve(command=new)["status"],"RECONCILE")
        r=command_tests.ApplicationCommandTests.receipt(self,new)
        self.assertEqual(self.store.record_verified(new,r,authorized=True,authenticated=True,
              independent_readback=True,readback_evidence="independent-1",observed_at=NOW)["status"],"RECONCILE")
    def test_concurrent_reservations_one_winner(self):
        gate=Barrier(6)
        def run(_):
            local=ledger.ApplicationLedger(self.path)
            gate.wait(timeout=10)
            return self.reserve(local)["status"]
        with ThreadPoolExecutor(max_workers=6) as pool:
            result=list(pool.map(run,range(6)))
        self.assertEqual(result.count("RESERVED"),1)
        self.assertEqual(result.count("RECONCILE"),5)
    def test_public_file_or_replacement_rejected(self):
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):ledger.ApplicationLedger(self.path)
        self.path.chmod(0o600)
        self.path.rename(self.path.with_suffix(".old"))
        ledger.ApplicationLedger(self.path)
        with self.assertRaises(ledger.LedgerConflict):self.reserve()
