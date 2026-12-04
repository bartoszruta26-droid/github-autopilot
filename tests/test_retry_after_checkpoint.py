"""AP-004/007: a persisted provider embargo survives a restart."""
import tempfile
from pathlib import Path
import unittest
from copy import deepcopy
from autopilot.checkpoint import plan_resume, save_checkpoint_file, load_checkpoint_file, validate_checkpoint
from autopilot.next_task import choose_next
from autopilot.continuity import decide_run

SHA="a"*40
BEFORE="2026-12-04T20:00:00+01:00"
END="2026-12-04T20:02:00+01:00"

def fixture(state="READY"):
    return {"version":1,"repository":"owner/repo","branch":"fix/test","head":SHA,
            "checkpointRevision":0,"tasks":[{"id":"one","state":state,"dependsOn":[],
            "acceptance":["check"],"evidence":[],"operationKey":"one-write","attempts":1}],
            "retryAfter":{"observedAt":BEFORE,"notBefore":END,"evidenceId":"github-rate-limit-1"}}

class DurableRetryAfterTests(unittest.TestCase):
    def test_existing_planner_must_not_request_remote_read_during_hold(self):
        for state in ("READY","ACTIVE","VERIFY"):
            cp=fixture(state)
            # Old planner treats this field as unknown and asks for a HEAD read.
            self.assertEqual(choose_next(cp,observed_head=None)["action"],"OBSERVE_CLOCK")
            self.assertEqual(plan_resume(cp)["action"],"OBSERVE_CLOCK")
    def test_observed_hold_blocks_every_stage_and_head_reconciliation(self):
        for state in ("READY","ACTIVE","VERIFY"):
            cp=fixture(state)
            for head in (None,SHA,"b"*40):
                for planner in (lambda:choose_next(cp,observed_head=head,observed_at="2026-12-04T19:01:00Z"),
                                lambda:plan_resume(cp,observed_head=head,observed_at="2026-12-04T19:01:00Z")):
                    self.assertEqual(planner()["action"],"WAIT_RETRY_AFTER")
    def test_expired_hold_resumes_unresolved_write_first(self):
        for state,action in (("ACTIVE","RECONCILE_ACTIVE"),("VERIFY","VERIFY_REMOTE"),("READY","EXECUTE")):
            cp=fixture(state)
            self.assertEqual(choose_next(cp,observed_head=SHA,observed_at=END)["action"],action)
    def test_continuity_preserves_hold(self):
        r=decide_run(fixture("ACTIVE"),observed_head=SHA,observed_at="2026-12-04T19:01:00Z")
        self.assertEqual(r["action"],"WAIT_RETRY_AFTER")
        self.assertFalse(r["terminal"])
    def test_persisted_hold_cannot_disappear_or_shorten(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"checkpoint.json";cp=fixture()
            save_checkpoint_file(cp,path)
            self.assertEqual(load_checkpoint_file(path),cp)
            for mode in ("remove","shorten","rollback"):
                changed=deepcopy(cp);changed["checkpointRevision"]=1
                if mode=="remove": del changed["retryAfter"]
                elif mode=="shorten": changed["retryAfter"]["notBefore"]="2026-12-04T19:01:00Z"
                else: changed["retryAfter"]["observedAt"]="2026-12-04T18:59:00Z"
                with self.assertRaises(ValueError):
                    save_checkpoint_file(changed,path,expected_revision=0)
            self.assertEqual(load_checkpoint_file(path),cp)
    def test_malformed_hold_rejected(self):
        for patch in ({"observedAt":"2026-12-04T19:00:00"},{"notBefore":"2026-12-04T18:59:00Z"},{"evidenceId":""}):
            cp=fixture();cp["retryAfter"].update(patch)
            with self.assertRaises(ValueError):validate_checkpoint(cp)
    def test_clock_regression_does_not_clear_hold(self):
        self.assertEqual(choose_next(fixture(),observed_head=SHA,observed_at="2026-12-04T18:59:00Z")["action"],"CLOCK_REGRESSED")

    def test_record_numeric_observation_and_revision(self):
        from autopilot.checkpoint import record_retry_after
        cp=fixture();cp.pop("retryAfter")
        updated=record_retry_after(cp,observed_at=BEFORE,delay_seconds=120,
                                   evidence_id="observed-429",expected_revision=0)
        self.assertEqual(updated["checkpointRevision"],1)
        self.assertEqual(updated["retryAfter"]["notBefore"],"2026-12-04T19:02:00+00:00")
        self.assertNotIn("retryAfter",cp)
        for kw in ({"delay_seconds":True},{"delay_seconds":-1},{"expected_revision":2},
                   {"delay_seconds":10**30}):
            args=dict(observed_at=BEFORE,delay_seconds=120,evidence_id="observed-429",expected_revision=0)
            args.update(kw)
            with self.assertRaises(ValueError): record_retry_after(cp,**args)
    def test_new_hold_extends_but_same_receipt_cannot_change(self):
        from autopilot.checkpoint import record_retry_after
        cp=fixture()
        later="2026-12-04T19:01:00Z"
        updated=record_retry_after(cp,observed_at=later,delay_seconds=180,
                                   evidence_id="another-429",expected_revision=0)
        self.assertEqual(updated["retryAfter"]["notBefore"],"2026-12-04T19:04:00+00:00")
        with self.assertRaises(ValueError):
            record_retry_after(cp,observed_at=later,delay_seconds=180,
                               evidence_id=cp["retryAfter"]["evidenceId"],expected_revision=0)
