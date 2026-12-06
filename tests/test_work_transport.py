import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call
from autopilot.work_orchestration import IDENTITY
from autopilot.work_store import WorkStore, Conflict
from autopilot.work_transport import JuliaGateway, WorkAdapter, WorkCoordinator, AdapterUnavailable, ReceiptError

BASE = "a"*40
RESULT = "b"*40

def order(**overrides):
    return dict(dict(orderId="J1", sessionId="session-a", taskId="T1",
                     operationKey="owner/repo:dev:T1", repository="owner/repo",
                     branch="dev", head=BASE, revision=1, scope="fix UI",
                     criteria=["test UI"]), **overrides)

def receipt(packet, **fields):
    r = {k: packet[k] for k in IDENTITY}
    r.update(attempt=packet["attempts"], workId="W1", status="RUNNING")
    r.update(fields)
    return r

class TransportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = WorkStore(Path(temp.name)/"state.sqlite")
        self.key = order()["operationKey"]
        self.authorize = Mock(return_value=True)
        self.policy = Mock(return_value=dict(required_checks=["verify"], require_change=True))
        self.gateway = JuliaGateway(self.store, self.authorize, self.policy)
        self.head_reader = Mock(return_value=BASE)
        self.launch = Mock(side_effect=receipt)
        self.observe = Mock(return_value=None)
        self.probe = Mock(return_value=None)
        self.authenticate = Mock(return_value=True)

    def adapter(self, route="NATIVE_WORK", **changes):
        return WorkAdapter(route, **dict(dict(launch=self.launch, observe=self.observe,
                           probe=self.probe, authenticate=self.authenticate), **changes))

    def coordinator(self, *adapters):
        return WorkCoordinator(self.store, authorize=self.authorize,
                               head_reader=self.head_reader, adapters=adapters)

    def accept(self):
        return self.gateway.accept(order())

    def test_gateway_denied_no_policy_or_write(self):
        self.authorize.return_value = False
        with self.assertRaises(PermissionError): self.accept()
        self.policy.assert_not_called()
        with self.assertRaises(KeyError): self.store.read(self.key)

    def test_gateway_pins_external_policy(self):
        record = self.gateway.accept(order(verificationPolicy={"requiredChecks":[]}))
        self.assertEqual(record["packet"]["verificationPolicy"]["requiredChecks"], ["verify"])

    def test_gateway_idempotent(self):
        self.assertEqual(self.accept(), self.accept())

    def test_missing_adapter_does_not_dispatch(self):
        initial = self.accept()
        self.assertEqual(self.coordinator().dispatch(self.key,initial["version"],
                          confirmation_required=False), initial)
        self.head_reader.assert_not_called()

    def test_native_receipt_and_durable_intent(self):
        initial = self.accept()
        def launch(p):
            self.assertEqual(self.store.read(self.key)["packet"], p)
            return receipt(p)
        self.launch.side_effect = launch
        result = self.coordinator(self.adapter()).dispatch(self.key,initial["version"],
                        confirmation_required=False)
        self.assertEqual(result["packet"]["state"],"RUNNING")
        self.assertEqual(result["packet"]["route"],"NATIVE_WORK")
        self.assertEqual(self.head_reader.call_args_list, [call("owner/repo","dev"), call("owner/repo","dev")])

    def test_native_preferred(self):
        initial = self.accept()
        secondary = Mock(side_effect=receipt)
        result = self.coordinator(self.adapter("JULIA_DELEGATION",launch=secondary),
                        self.adapter()).dispatch(self.key,initial["version"],confirmation_required=False)
        self.assertEqual(result["packet"]["route"],"NATIVE_WORK")
        secondary.assert_not_called()

    def test_julia_fallback(self):
        initial = self.accept()
        result = self.coordinator(self.adapter("JULIA_DELEGATION")).dispatch(
            self.key,initial["version"],confirmation_required=False)
        self.assertEqual(result["packet"]["route"],"JULIA_DELEGATION")

    def test_confirmation_gate(self):
        initial = self.accept()
        result = self.coordinator(self.adapter()).dispatch(
            self.key,initial["version"],confirmation_required=True)
        self.assertEqual(result["packet"]["state"],"AWAIT_PLATFORM_CONFIRMATION")
        self.launch.assert_not_called()

    def test_timeout_preserves_intent_and_no_replay(self):
        initial = self.accept()
        self.launch.side_effect = TimeoutError
        c = self.coordinator(self.adapter())
        with self.assertRaises(TimeoutError): c.dispatch(self.key,initial["version"],confirmation_required=False)
        pending = self.store.read(self.key)
        self.assertEqual(pending["packet"]["state"],"DISPATCH_PENDING")
        self.assertEqual(c.dispatch(self.key,pending["version"],confirmation_required=False), pending)
        self.launch.assert_called_once()

    def test_unauthenticated_receipt_not_accepted(self):
        initial = self.accept()
        self.authenticate.return_value = False
        with self.assertRaises(PermissionError):
            self.coordinator(self.adapter()).dispatch(self.key,initial["version"],confirmation_required=False)
        self.assertEqual(self.store.read(self.key)["packet"]["state"],"DISPATCH_PENDING")

    def test_stale_receipt_not_accepted(self):
        initial = self.accept()
        self.launch.side_effect = lambda p: receipt(p, attempt=0)
        with self.assertRaises(ReceiptError):
            self.coordinator(self.adapter()).dispatch(self.key,initial["version"],confirmation_required=False)
        self.assertEqual(self.store.read(self.key)["packet"]["state"],"DISPATCH_PENDING")

    def test_stale_head_no_external_launch(self):
        initial = self.accept()
        self.head_reader.return_value = RESULT
        with self.assertRaises(Conflict):
            self.coordinator(self.adapter()).dispatch(self.key,initial["version"],confirmation_required=False)
        self.launch.assert_not_called()

    def test_head_changes_after_reservation_no_external_launch(self):
        initial = self.accept()
        self.head_reader.side_effect = [BASE, RESULT]
        c = self.coordinator(self.adapter())
        with self.assertRaises(Conflict):
            c.dispatch(self.key, initial["version"], confirmation_required=False)
        self.launch.assert_not_called()
        p = self.store.read(self.key)
        self.assertEqual(p["packet"]["state"], "DISPATCH_PENDING")
        self.assertEqual(p["packet"]["attempts"], 1)
        self.assertEqual(c.dispatch(self.key, p["version"], confirmation_required=False), p)

    def test_poll_routes_to_original_adapter(self):
        initial = self.accept()
        c = self.coordinator(self.adapter("JULIA_DELEGATION"))
        running = c.dispatch(self.key,initial["version"],confirmation_required=False)
        with self.assertRaises(AdapterUnavailable):
            self.coordinator(self.adapter()).poll(self.key,running["version"])

    def test_recover_requires_authenticated_correlated_absence(self):
        initial = self.accept()
        self.launch.return_value = None
        self.launch.side_effect = None
        c = self.coordinator(self.adapter())
        p = c.dispatch(self.key,initial["version"],confirmation_required=False)
        self.assertEqual(c.recover(self.key,p["version"]),p)
        self.probe.side_effect = lambda packet: receipt(packet,effect="ABSENT",attempt=0)
        with self.assertRaises(ReceiptError): c.recover(self.key,p["version"])
        self.probe.side_effect = lambda packet: receipt(packet,effect="ABSENT")
        self.authenticate.return_value = False
        with self.assertRaises(PermissionError): c.recover(self.key,p["version"])
        self.authenticate.return_value = True
        self.assertEqual(c.recover(self.key,p["version"])["packet"]["state"],"HANDOFF_READY")

    def test_complete_cycle_independent_verification(self):
        initial = self.accept()
        c = self.coordinator(self.adapter())
        r = c.dispatch(self.key,initial["version"],confirmation_required=False)
        self.observe.side_effect = lambda p: receipt(p,status="SUCCEEDED",resultHead=RESULT)
        v = c.poll(self.key,r["version"])
        self.assertEqual(v["packet"]["state"],"VERIFY_PENDING")
        proof = receipt(v["packet"],resultHead=RESULT,branchHead=RESULT,
                        ancestryVerified=True,scopeVerified=True,
                        criteria=[dict(index=0,passed=True,ref="test:1")],
                        checks=[dict(name="verify",head=RESULT,status="success",ref="ci:1")])
        with self.assertRaises(PermissionError):
            c.verify(self.key,v["version"],proof,authenticate_independent=lambda *_:False)
        done = c.verify(self.key,v["version"],proof,authenticate_independent=lambda *_:True)
        self.assertEqual(done["packet"]["state"],"VERIFIED")
        self.assertEqual(self.store.report(self.key)["verifiedCommit"],RESULT)

    def test_authorization_rechecked_before_dispatch(self):
        initial = self.accept()
        self.authorize.return_value = False
        with self.assertRaises(PermissionError):
            self.coordinator(self.adapter()).dispatch(self.key,initial["version"],confirmation_required=False)
        self.launch.assert_not_called()

    def test_revocation_after_reservation_stops_launch(self):
        initial = self.accept()
        self.authorize.side_effect = lambda action, p: p["state"] != "DISPATCH_PENDING"
        with self.assertRaises(PermissionError):
            self.coordinator(self.adapter()).dispatch(self.key,initial["version"],confirmation_required=False)
        self.launch.assert_not_called()
        self.assertEqual(self.store.read(self.key)["packet"]["state"],"DISPATCH_PENDING")

    def test_malformed_work_receipts_are_rejected(self):
        for i, changes in enumerate((dict(workId=""), dict(status=[]),
                                     dict(status="SUCCEEDED",resultHead="bad"),
                                     dict(workId="a\n b"))):
            key = "malformed-"+str(i)
            record = self.gateway.accept(order(operationKey=key,branch="dev-"+str(i)))
            self.launch.side_effect = lambda p: receipt(p, **changes)
            with self.subTest(changes=changes), self.assertRaises(ReceiptError):
                self.coordinator(self.adapter()).dispatch(key,record["version"],confirmation_required=False)
            self.assertEqual(self.store.read(key)["packet"]["state"],"DISPATCH_PENDING")

    def test_diagnose_without_host_invocation(self):
        initial=self.accept()
        c=self.coordinator(self.adapter())
        r=c.diagnose(self.key,initial["version"],observed_at="2026-12-03T18:00:00Z")
        self.assertEqual(r["action"],"HANDOFF_READY")
        self.launch.assert_not_called()
        self.observe.assert_not_called()
        self.probe.assert_not_called()
        self.head_reader.assert_not_called()

    def test_failure_reconciliation_never_relaunches(self):
        initial=self.accept()
        c=self.coordinator(self.adapter())
        r=c.dispatch(self.key,initial["version"],confirmation_required=False)
        self.observe.side_effect=lambda p: receipt(p,status="FAILED")
        failed=c.poll(self.key,r["version"])
        proof=receipt(failed["packet"],status="FAILED",branchHead=BASE,
                      terminalConfirmed=True,effectsReconciled=True,scopeVerified=True,ref="audit:1")
        with self.assertRaises(PermissionError):
            c.reconcile_failed(self.key,failed["version"],proof,authenticate_independent=lambda *_:False)
        done=c.reconcile_failed(self.key,failed["version"],proof,authenticate_independent=lambda *_:True)
        self.assertEqual(done["packet"]["state"],"FAILED")
        self.assertEqual(c.diagnose(self.key,done["version"],observed_at="2026-12-03T18:00:00Z")
                         ["action"],"FAILED_RECONCILED")
        self.launch.assert_called_once()

    def test_wrong_work_id_rejected_after_binding(self):
        initial = self.accept()
        c = self.coordinator(self.adapter())
        r = c.dispatch(self.key,initial["version"],confirmation_required=False)
        self.observe.side_effect = lambda p: receipt(p,workId="W2")
        with self.assertRaises(ReceiptError):
            c.poll(self.key,r["version"])
        self.assertEqual(self.store.read(self.key),r)

    def test_revocation_before_recovery_probe(self):
        initial = self.accept()
        self.launch.side_effect = None
        self.launch.return_value = None
        c = self.coordinator(self.adapter())
        p = c.dispatch(self.key,initial["version"],confirmation_required=False)
        self.authorize.side_effect = [True, False]
        with self.assertRaises(PermissionError):
            c.recover(self.key,p["version"])
        self.probe.assert_not_called()
        self.assertEqual(self.store.read(self.key),p)

    def test_timed_dispatch_expiry_before_reservation_never_launches(self):
        from autopilot.time_budget import start_budget
        from autopilot.work_transport import DispatchAdmissionError
        budget=start_budget("2026-12-05T10:00:00Z",minutes=1)
        initial=self.accept()
        c=self.coordinator(self.adapter())
        clock=Mock(side_effect=["2026-12-05T10:00:59Z","2026-12-05T10:01:00Z"])
        with self.assertRaises(DispatchAdmissionError) as caught:
            c.dispatch(self.key,initial["version"],confirmation_required=False,
                       time_budget=budget,clock=clock)
        self.assertEqual(caught.exception.state,"TIME_END")
        self.assertEqual(caught.exception.budget["deadlineAt"],budget["deadlineAt"])
        self.assertEqual(self.store.read(self.key),initial)
        self.launch.assert_not_called()

    def test_timed_dispatch_expiry_after_reservation_retains_claim(self):
        from autopilot.time_budget import start_budget
        from autopilot.work_transport import DispatchAdmissionError
        budget=start_budget("2026-12-05T10:00:00Z",minutes=1)
        initial=self.accept()
        c=self.coordinator(self.adapter())
        clock=Mock(side_effect=["2026-12-05T10:00:57Z","2026-12-05T10:00:58Z",
                                "2026-12-05T10:01:00Z"])
        with self.assertRaises(DispatchAdmissionError):
            c.dispatch(self.key,initial["version"],confirmation_required=False,
                       time_budget=budget,clock=clock)
        pending=self.store.read(self.key)
        self.assertEqual(pending["packet"]["state"],"DISPATCH_PENDING")
        self.assertEqual(pending["packet"]["attempts"],1)
        self.launch.assert_not_called()
        self.assertEqual(c.dispatch(self.key,pending["version"],confirmation_required=False,
                                    time_budget=budget,clock=clock),pending)

    def test_timed_dispatch_rejects_missing_or_regressed_clock(self):
        from autopilot.time_budget import start_budget
        from autopilot.work_transport import DispatchAdmissionError
        initial=self.accept()
        budget=start_budget("2026-12-05T10:00:00Z",minutes=1)
        c=self.coordinator(self.adapter())
        with self.assertRaises(ValueError):
            c.dispatch(self.key,initial["version"],confirmation_required=False,time_budget=budget)
        for observed,state in ((None,"OBSERVE_CLOCK"),("2026-12-05T09:59:59Z","CLOCK_REGRESSED")):
            with self.subTest(state=state),self.assertRaises(DispatchAdmissionError) as caught:
                c.dispatch(self.key,initial["version"],confirmation_required=False,
                           time_budget=budget,clock=lambda:observed)
            self.assertEqual(caught.exception.state,state)
        self.assertEqual(self.store.read(self.key),initial)
        self.head_reader.assert_not_called()
        self.launch.assert_not_called()

    def test_timed_dispatch_preserves_deadline_and_authorization(self):
        from autopilot.time_budget import start_budget
        budget=start_budget("2026-12-05T10:00:00Z",minutes=1)
        initial=self.accept()
        c=self.coordinator(self.adapter())
        observed=Mock(side_effect=["2026-12-05T10:00:01Z","2026-12-05T10:00:02Z",
                                   "2026-12-05T10:00:03Z"])
        record=c.dispatch(self.key,initial["version"],confirmation_required=False,
                          time_budget=budget,clock=observed)
        self.assertEqual(record["packet"]["state"],"RUNNING")
        self.assertEqual(observed.call_count,3)
        self.assertEqual(budget["lastObservedAt"],budget["startedAt"])
        self.launch.assert_called_once()

    def test_revocation_during_second_head_observation_stops_launch(self):
        initial=self.accept()
        def read_head(*_):
            if self.head_reader.call_count==2:
                self.authorize.return_value=False
            return BASE
        self.head_reader.side_effect=read_head
        c=self.coordinator(self.adapter())
        with self.assertRaises(PermissionError):
            c.dispatch(self.key,initial["version"],confirmation_required=False)
        self.launch.assert_not_called()
        pending=self.store.read(self.key)
        self.assertEqual(pending["packet"]["state"],"DISPATCH_PENDING")
        self.assertEqual(pending["packet"]["attempts"],1)
        self.authorize.return_value=True
        self.assertEqual(c.dispatch(self.key,pending["version"],
                                    confirmation_required=False),pending)
        self.launch.assert_not_called()

if __name__ == "__main__":
    unittest.main()


class DurableWatchdogTransportTests(unittest.TestCase):
    setUp = TransportTests.setUp
    adapter = TransportTests.adapter
    coordinator = TransportTests.coordinator
    accept = TransportTests.accept

    def test_tick_reads_original_bound_worker_only_after_gate(self):
        initial=self.accept()
        c=self.coordinator(self.adapter())
        running=c.dispatch(self.key,initial["version"],confirmation_required=False)
        self.observe.side_effect=lambda p: receipt(p,status="SUCCEEDED",resultHead=RESULT)
        from autopilot.time_budget import start_budget
        start="2026-12-06T14:00:00Z"
        result=c.watchdog_tick(self.key,running["version"],
                  clock=lambda:start,poll_bound=True,time_budget=start_budget(start,minutes=45))
        self.assertTrue(result["polled"])
        self.assertEqual(result["action"],"VERIFY_RESULT")
        self.assertEqual(self.store.read(self.key)["packet"]["state"],"VERIFY_PENDING")
        self.launch.assert_called_once()
        self.observe.assert_called_once()
        self.probe.assert_not_called()

    def test_tick_rechecks_deadline_before_read(self):
        from autopilot.time_budget import start_budget
        initial=self.accept()
        c=self.coordinator(self.adapter())
        running=c.dispatch(self.key,initial["version"],confirmation_required=False)
        start="2026-12-06T14:00:00Z"
        clock=iter((start,"2026-12-06T14:45:00Z")).__next__
        result=c.watchdog_tick(self.key,running["version"],clock=clock,poll_bound=True,
                  time_budget=start_budget(start,minutes=45))
        self.assertEqual(result["action"],"TIME_END")
        self.assertFalse(result["polled"])
        self.observe.assert_not_called()

    def test_tick_respects_persisted_hold_and_no_implicit_dispatch(self):
        initial=self.accept()
        c=self.coordinator(self.adapter())
        start="2026-12-06T14:00:00Z"
        result=c.watchdog_tick(self.key,initial["version"],clock=lambda:start,poll_bound=True)
        self.assertEqual(result["action"],"HANDOFF_READY")
        self.launch.assert_not_called()
        running=c.dispatch(self.key,initial["version"],confirmation_required=False)
        c.watchdog_tick(self.key,running["version"],clock=lambda:start,rate_limited=True,
                        retry_at="2026-12-06T14:05:00Z",poll_bound=True)
        self.store=WorkStore(self.store.path)
        c=self.coordinator(self.adapter())
        result=c.watchdog_tick(self.key,running["version"],
                  clock=lambda:"2026-12-06T14:02:00Z",poll_bound=True)
        self.assertEqual(result["action"],"WAIT_RETRY_AFTER")
        self.assertFalse(result["polled"])
        self.observe.assert_not_called()


    def test_tick_does_not_poll_without_bound_budget(self):
        initial=self.accept()
        c=self.coordinator(self.adapter())
        running=c.dispatch(self.key,initial["version"],confirmation_required=False)
        result=c.watchdog_tick(self.key,running["version"],
                  clock=lambda:"2026-12-06T14:00:00Z",poll_bound=True)
        self.assertEqual(result["pollReason"],"BUDGET_REQUIRED")
        self.assertFalse(result["polled"])
        self.observe.assert_not_called()
