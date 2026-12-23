"""AP-038 reconnect only on exact authenticated resume acknowledgement."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from autopilot.application_ledger import ApplicationLedger, LedgerConflict
import test_application_event_cursor as cursor

class ReconnectTests(unittest.TestCase):
    def setUp(self):
        fixture=cursor.CursorTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.store=fixture.store
        self.command=fixture.command
        self.auth=fixture.auth
        self.path=fixture.path
        self.frame=fixture.frame
        fixture.reserve()
        fixture.start()
        self.running=fixture.advance()
    def drop(self,revision=1,**kw):
        result=self.store.disconnect_event_cursor(self.command,expected_revision=revision,
                    **dict(dict(self.auth,connection_closed=True),**kw))
        self.last_drop=result
        return result
    def ack(self,state=None,**kw):
        state=state or self.running["state"]
        revision=getattr(self,"last_drop",{}).get("revision",2)
        return dict(streamId=state["streamId"],commandId=state["commandId"],
                    handoffSha256=state["handoffSha256"],sequence=state["sequence"],
                    lastEventSha256=state["lastEventSha256"],protocol=state["protocol"],
                    evidenceId="provider-resume-"+str(revision),disconnectRevision=revision,
                    observedAt=self.auth["observed_at"],**kw)
    def resume(self,ack=None,revision=2,**kw):
        return self.store.resume_event_cursor(self.command,ack or self.ack(),
                    expected_revision=revision,previous_connection_closed=True,
                    **dict(self.auth,**kw))
    def test_disconnect_restart_exact_resume(self):
        d=self.drop()
        self.assertEqual(d["action"],"POLL_RECONCILE")
        self.assertEqual(d["revision"],2)
        self.assertTrue(d["resumeEligible"])
        self.store=ApplicationLedger(self.path)
        r=self.resume()
        self.assertEqual(r["action"],"RESUME_OBSERVATION")
        self.assertEqual(r["revision"],3)
        self.assertEqual(r["state"]["sequence"],1)
        self.assertFalse(r["dispatchAuthorized"])
        a=self.store.advance_event_cursor(self.command,self.frame(2,"RUNNING"),
                    expected_revision=3,**self.auth)
        self.assertEqual(a["state"]["sequence"],2)
    def test_mismatch_and_unconfirmed_closed_fail_without_resume(self):
        self.drop()
        for patch in ({"sequence":0},{"streamId":"other"},{"lastEventSha256":"a"*64},
                      {"handoffSha256":"b"*64},{"observedAt":"2026-12-04T20:01:03Z"}):
            self.assertNotEqual(self.resume(dict(self.ack(),**patch))["action"],"RESUME_OBSERVATION")
        r=self.store.resume_event_cursor(self.command,self.ack(),expected_revision=2,
                   previous_connection_closed=False,**self.auth)
        self.assertNotEqual(r["action"],"RESUME_OBSERVATION")
        self.assertEqual(self.resume()["action"],"RESUME_OBSERVATION")
    def test_terminal_or_gap_never_reopens(self):
        for frame in (self.frame(2,"SUCCESS"),self.frame(3,"RUNNING")):
            # independent operation fixture for each branch
            fixture=cursor.CursorTests();fixture.setUp()
            self.addCleanup(fixture.doCleanups)
            fixture.reserve();fixture.start();fixture.advance()
            r=fixture.advance(1,raw=frame)
            d=fixture.store.disconnect_event_cursor(fixture.command,
                      expected_revision=r["revision"],connection_closed=True,**fixture.auth)
            self.assertFalse(d["resumeEligible"])
            result=fixture.store.resume_event_cursor(fixture.command,self.ack(r["state"]),
                      expected_revision=d["revision"],previous_connection_closed=True,**fixture.auth)
            self.assertEqual(result["action"],"POLL_RECONCILE")
    def test_stale_cas_denied(self):
        self.drop()
        with self.assertRaises(LedgerConflict):self.resume(revision=1)
    def test_expired_or_unauthorized_cannot_resume(self):
        self.drop()
        for kw in (dict(authorized=False),dict(authenticated=False),
                   dict(observed_at="2026-12-04T20:10:00Z")):
            self.assertEqual(self.resume(**kw)["action"],"BLOCKED")
    def test_three_resume_limit(self):
        revision=1
        for n in range(3):
            d=self.drop(revision)
            self.assertTrue(d["resumeEligible"])
            r=self.resume(revision=d["revision"])
            self.assertEqual(r["action"],"RESUME_OBSERVATION")
            revision=r["revision"]
        d=self.drop(revision)
        self.assertFalse(d["resumeEligible"])
        self.assertEqual(self.resume(revision=d["revision"])["action"],"POLL_RECONCILE")

    def test_old_ack_cannot_authorize_later_disconnect(self):
        d=self.drop()
        old=self.ack()
        r=self.resume(old,revision=d["revision"])
        d=self.drop(r["revision"])
        self.assertNotEqual(self.resume(old,revision=d["revision"])["action"],"RESUME_OBSERVATION")
        self.assertEqual(self.resume(revision=d["revision"])["action"],"RESUME_OBSERVATION")

    def test_omitted_closure_observation_cannot_resume(self):
        result=self.store.disconnect_event_cursor(self.command,expected_revision=1,**self.auth)
        self.assertFalse(result["resumeEligible"])
        self.assertEqual(self.resume(revision=result["revision"])["action"],"POLL_RECONCILE")
        later=self.drop(revision=result["revision"],connection_closed=True)
        self.assertFalse(later["resumeEligible"])

    def test_conflicting_same_sequence_remains_poll_only_after_restart(self):
        original = self.running["state"]
        # A second well-formed frame on the same sequence is not an exact replay.
        clash = self.store.advance_event_cursor(self.command, self.frame(1, "SUCCESS"),
                     expected_revision=self.running["revision"], **self.auth)
        self.assertEqual(clash["action"], "POLL_RECONCILE")
        self.assertEqual(clash["state"]["sequence"], original["sequence"])
        self.assertEqual(clash["state"]["lastEventSha256"], original["lastEventSha256"])
        self.assertFalse(clash["dispatchAuthorized"])

        # Reopen the same SQLite file in a new interpreter without fixture state.
        probe = """
import json, sys
from autopilot.application_ledger import ApplicationLedger
fixture = json.load(sys.stdin)
ledger = ApplicationLedger(fixture["path"])
status = ledger.event_cursor(fixture["command"], **fixture["auth"])
late = ledger.advance_event_cursor(fixture["command"], fixture["frame"].encode(),
           expected_revision=status["revision"], **fixture["auth"])
print(json.dumps({"status": status, "late": late}))
"""
        observed = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=Path(__file__).resolve().parents[1],
            input=json.dumps({"path": str(self.path), "command": self.command,
                              "auth": self.auth, "frame": self.frame(2, "RUNNING").decode()}),
            text=True, capture_output=True, check=True, timeout=10,
        )
        child = json.loads(observed.stdout)
        self.assertEqual(child["status"]["state"], clash["state"])
        self.assertEqual(child["late"]["action"], "POLL_RECONCILE")
        self.assertEqual(child["late"]["state"]["sequence"], original["sequence"])
        self.assertEqual(child["late"]["revision"], clash["revision"])
        self.assertFalse(child["late"]["dispatchAuthorized"])

        self.store = ApplicationLedger(self.path)
        saved = self.store.event_cursor(self.command, **self.auth)
        self.assertEqual(saved["revision"], clash["revision"])
        self.assertEqual(saved["state"], clash["state"])
        dropped = self.drop(revision=saved["revision"])
        self.assertFalse(dropped["resumeEligible"])
        result = self.resume(self.ack(original), revision=dropped["revision"])
        self.assertEqual(result["action"], "POLL_RECONCILE")
        self.assertFalse(result["dispatchAuthorized"])
        self.assertEqual(self.store.reserve(self.command, **self.auth)["status"], "RECONCILE")

    def test_independent_readback_closes_conflict_without_reopening_stream(self):
        conflict = self.store.advance_event_cursor(self.command, self.frame(1, "SUCCESS"),
                        expected_revision=self.running["revision"], **self.auth)
        self.assertEqual(conflict["action"], "POLL_RECONCILE")
        self.assertEqual(self.store.reserve(self.command, **self.auth)["status"], "RECONCILE")
        receipt = cursor.integration.receipts.ApplicationCommandTests.receipt(self, self.command)
        verified = self.store.record_verified(self.command, receipt, independent_readback=True,
                        readback_evidence="synthetic-independent-read", **self.auth)
        self.assertEqual(verified["status"], "VERIFIED")

        self.store = ApplicationLedger(self.path)
        late = self.store.advance_event_cursor(self.command, self.frame(2, "RUNNING"),
                        expected_revision=conflict["revision"], **self.auth)
        self.assertEqual(late["action"], "VERIFY_EXISTING")
        self.assertFalse(late["dispatchAuthorized"])
        saved = self.store.status(self.command, **self.auth)
        self.assertEqual(saved["localState"], "VERIFIED")
        self.assertFalse(saved["remoteEffectVerified"])
        self.assertFalse(saved["dispatchAuthorized"])

    def test_second_independent_readback_does_not_replace_verified_evidence(self):
        conflict = self.store.advance_event_cursor(self.command, self.frame(1, "SUCCESS"),
                        expected_revision=self.running["revision"], **self.auth)
        self.assertEqual(conflict["action"], "POLL_RECONCILE")
        receipt = cursor.integration.receipts.ApplicationCommandTests.receipt(self, self.command)
        original = dict(independent_readback=True, readback_evidence="synthetic-first-read")
        self.assertEqual(self.store.record_verified(self.command, receipt,
                        **original, **self.auth)["status"], "VERIFIED")
        saved = self.store.status(self.command, **self.auth)
        self.store = ApplicationLedger(self.path)
        changed = self.store.record_verified(self.command, receipt,
                        independent_readback=True, readback_evidence="synthetic-second-read",
                        **self.auth)
        self.assertEqual(changed, {"status": "RECONCILE", "reason": "VERIFICATION_CHANGED"})
        self.assertEqual(self.store.status(self.command, **self.auth), saved)
        self.assertEqual(self.store.record_verified(self.command, receipt,
                        **original, **self.auth)["status"], "VERIFIED")
        self.assertEqual(self.store.status(self.command, **self.auth), saved)
        self.assertFalse(saved["remoteEffectVerified"])
        self.assertFalse(saved["dispatchAuthorized"])

    def test_missing_independent_readback_cannot_revalidate_saved_verification(self):
        conflict = self.store.advance_event_cursor(self.command, self.frame(1, "SUCCESS"),
                        expected_revision=self.running["revision"], **self.auth)
        self.assertEqual(conflict["action"], "POLL_RECONCILE")
        receipt = cursor.integration.receipts.ApplicationCommandTests.receipt(self, self.command)
        original = dict(independent_readback=True, readback_evidence="synthetic-first-read")
        self.assertEqual(self.store.record_verified(self.command, receipt,
                        **original, **self.auth)["status"], "VERIFIED")
        saved = self.store.status(self.command, **self.auth)
        self.store = ApplicationLedger(self.path)
        for independent, evidence in ((False, "synthetic-first-read"),
                                      (True, None), (True, receipt["evidenceId"])):
            with self.subTest(independent=independent, evidence=evidence):
                result = self.store.record_verified(self.command, receipt,
                            independent_readback=independent, readback_evidence=evidence,
                            **self.auth)
                self.assertEqual(result["status"], "RECONCILE")
                self.assertEqual(result["reason"], "INDEPENDENT_READBACK_REQUIRED")
                self.assertEqual(self.store.status(self.command, **self.auth), saved)
        self.assertFalse(saved["remoteEffectVerified"])
        self.assertFalse(saved["dispatchAuthorized"])
