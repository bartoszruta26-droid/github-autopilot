import unittest
from copy import deepcopy
from autopilot.work_watchdog import inspect_work
from autopilot.work_orchestration import julia_gateway, work_orchestrator, work_dispatcher, work_monitor, IDENTITY
from autopilot.time_budget import start_budget

START="2026-12-03T18:00:00Z"
LATER="2026-12-03T18:02:00Z"
BASE="a"*40
RESULT="b"*40
def order(**kw):
    return dict(dict(orderId="J1",sessionId="s1",taskId="t1",operationKey="op",
                     repository="owner/repo",branch="dev",head=BASE,revision=1,
                     scope="test",criteria=["test"]),**kw)
def record(packet,version=0):
    return dict(packet=packet,version=version)

class WatchdogTests(unittest.TestCase):
    def setUp(self):
        self.ready=work_orchestrator(julia_gateway(order(),authorized=True))
        self.pending=work_dispatcher(self.ready,authorized=True,native_available=True,
                                     julia_available=False,confirmation_required=False)
        self.receipt={k:self.pending[k] for k in IDENTITY}
        self.receipt.update(attempt=1,workId="W1",status="RUNNING")
        self.running=work_monitor(self.pending,self.receipt)
        self.verify=work_monitor(self.running,dict(self.receipt,status="SUCCEEDED",resultHead=RESULT))
    def check(self,p,version=1,at=START,**kw):
        return inspect_work(record(p,version),observed_at=at,authorized=True,**kw)
    def test_initial_pending_does_not_infer_stall(self):
        r=self.check(self.pending)
        self.assertEqual((r["action"],r["idleSeconds"],r["stalled"]),("OBSERVE_DISPATCH",0,False))
    def test_stalled_pending_never_dispatches(self):
        s=self.check(self.pending)["snapshot"]
        r=self.check(self.pending,at=LATER,previous=s)
        self.assertEqual((r["action"],r["idleSeconds"],r["stalled"]),("RECONCILE_DISPATCH",120,True))
    def test_repeated_receipt_does_not_reset_progress(self):
        s=self.check(self.running)["snapshot"]
        r=self.check(self.running,version=2,at=LATER,previous=s)
        self.assertEqual(r["idleSeconds"],120)
    def test_transition_resets_progress(self):
        s=self.check(self.pending)["snapshot"]
        r=self.check(self.running,version=2,at=LATER,previous=s)
        self.assertEqual((r["action"],r["idleSeconds"]),("POLL_WORK",0))
    def test_running_stall_not_retry(self):
        s=self.check(self.running)["snapshot"]
        r=self.check(self.running,at="2026-12-03T18:10:00Z",previous=s)
        self.assertEqual(r["action"],"INSPECT_WORK")
    def test_verify_stall_not_success(self):
        s=self.check(self.verify)["snapshot"]
        r=self.check(self.verify,at="2026-12-03T18:05:00Z",previous=s)
        self.assertEqual(r["action"],"INSPECT_VERIFICATION")
    def test_confirmation_remains_confirmation(self):
        p=work_dispatcher(self.ready,authorized=True,native_available=True,julia_available=False,confirmation_required=True)
        s=self.check(p)["snapshot"]
        self.assertEqual(self.check(p,at=LATER,previous=s)["action"],"AWAIT_PLATFORM_CONFIRMATION")
    def test_handoff_not_started(self):
        self.assertEqual(self.check(self.ready)["action"],"HANDOFF_READY")
    def test_failed_needs_reconciliation(self):
        p=work_monitor(self.running,dict(self.receipt,status="FAILED"))
        self.assertEqual(self.check(p)["action"],"RECONCILE_FAILED")
    def test_legacy_verified_requires_evidence(self):
        self.assertEqual(self.check(dict(self.verify,state="VERIFIED"))["action"],"INSPECT_EVIDENCE")
    def test_missing_clock(self):
        s=self.check(self.pending)["snapshot"]
        r=self.check(self.pending,at=None,previous=s)
        self.assertEqual(r["action"],"OBSERVE_CLOCK")
        self.assertEqual(r["snapshot"],s)
    def test_regressing_clock(self):
        s=self.check(self.pending,at=LATER)["snapshot"]
        r=self.check(self.pending,previous=s)
        self.assertEqual(r["action"],"CLOCK_REGRESSED")
        self.assertEqual(r["snapshot"],s)
    def test_wrong_order_rejected(self):
        s=self.check(self.ready)["snapshot"]
        with self.assertRaises(ValueError):
            self.check(dict(self.ready,operationKey="other"),previous=s)
    def test_same_revision_changed_rejected(self):
        s=self.check(self.pending)["snapshot"]
        with self.assertRaises(ValueError): self.check(self.running,previous=s)
    def test_revision_regression_rejected(self):
        s=self.check(self.pending,version=3)["snapshot"]
        with self.assertRaises(ValueError): self.check(self.pending,previous=s)
    def test_attempt_regression_rejected(self):
        s=self.check(self.pending)["snapshot"]
        with self.assertRaises(ValueError): self.check(self.ready,version=2,previous=s)
    def test_rate_limit_blocks_even_reconciliation(self):
        s=self.check(self.pending)["snapshot"]
        r=self.check(self.pending,at=LATER,previous=s,rate_limited=True,retry_at="2026-12-03T18:03:00Z")
        self.assertEqual((r["action"],r["delaySeconds"]),("WAIT_RETRY_AFTER",60))
    def test_unknown_embargo(self):
        self.assertEqual(self.check(self.pending,rate_limited=True)["action"],"OBSERVE_RETRY_AFTER")
    def test_expired_embargo_does_not_launch(self):
        s=self.check(self.pending)["snapshot"]
        self.assertEqual(self.check(self.pending,at=LATER,previous=s,rate_limited=True,retry_at=LATER)["action"],"RECONCILE_DISPATCH")
    def test_time_end_preserves_snapshot(self):
        r=self.check(self.pending,at=LATER,time_budget=start_budget(START,minutes=1))
        self.assertEqual(r["action"],"TIME_END")
        self.assertEqual(r["state"],"DISPATCH_PENDING")
    def test_drain_can_observe_existing_work(self):
        r=self.check(self.pending,at=LATER,time_budget=start_budget(START,minutes=3),reserve_seconds=60)
        self.assertEqual(r["action"],"OBSERVE_DISPATCH")
    def test_denied(self):
        with self.assertRaises(PermissionError):
            inspect_work(record(self.ready),observed_at=START,authorized=False)
    def test_invalid_thresholds(self):
        for v in (0,True,86401):
            with self.subTest(v=v),self.assertRaises(ValueError):
                self.check(self.ready,thresholds=dict(DISPATCH_PENDING=v,RUNNING=600,VERIFY_PENDING=300))
    def test_no_mutation_and_no_raw_identity_in_snapshot(self):
        before=deepcopy(self.running)
        r=self.check(self.running)
        self.assertEqual(self.running,before)
        self.assertNotIn("owner/repo",str(r["snapshot"]))
        self.assertNotIn("W1",str(r["snapshot"]))

    def test_bound_work_cannot_be_replaced_or_unbound(self):
        s = self.check(self.running)["snapshot"]
        for p in (dict(self.running, workId="W2"),
                  dict(self.running, attempts=2),
                  dict(self.running, route="JULIA_DELEGATION"), self.pending):
            with self.subTest(packet=p), self.assertRaisesRegex(ValueError, "Bound Work"):
                self.check(p, version=2, at=LATER, previous=s)

    def test_bound_result_cannot_change_or_disappear(self):
        s = self.check(self.verify)["snapshot"]
        for p in (dict(self.verify, resultHead="c"*40), self.running):
            with self.subTest(packet=p), self.assertRaisesRegex(ValueError, "Bound result"):
                self.check(p, version=2, at=LATER, previous=s)

    def test_bound_work_can_progress_to_same_result(self):
        s = self.check(self.running)["snapshot"]
        r = self.check(self.verify, version=2, at=LATER, previous=s)
        self.assertEqual(r["action"], "VERIFY_RESULT")
        self.assertEqual(r["snapshot"]["boundDigest"], s["boundDigest"])
        self.assertIsNotNone(r["snapshot"]["resultDigest"])

    def test_legacy_snapshot_can_be_upgraded_without_raw_identity(self):
        s = self.check(self.running)["snapshot"]
        del s["boundDigest"], s["resultDigest"]
        r = self.check(self.running, at=LATER, previous=s)
        self.assertEqual(r["idleSeconds"], 120)
        self.assertRegex(r["snapshot"]["boundDigest"], r"^[a-f0-9]{64}$")
        self.assertNotIn("W1", str(r["snapshot"]))

    def test_invalid_or_partial_binding_snapshot_rejected(self):
        s = self.check(self.verify)["snapshot"]
        for bad in (dict(s, boundDigest=None), dict(s, resultDigest="bad"),
                    {k:v for k,v in s.items() if k != "boundDigest"}):
            with self.subTest(snapshot=bad), self.assertRaises(ValueError):
                self.check(self.verify, previous=bad)
