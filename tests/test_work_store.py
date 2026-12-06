"""Local reference implementation for durable Julia/Work orchestration."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from autopilot.work_store import WorkStore, Conflict
from autopilot.concurrency import ResourceBusy
from autopilot.work_evidence import EvidenceError

def order(**overrides):
    return dict(dict(orderId="J1", sessionId="session-a", taskId="T1",
                     operationKey="owner/repo:dev:T1", repository="owner/repo",
                     branch="dev", head="a"*40, revision=1, scope="fix UI",
                     criteria=["test UI"]), **overrides)

def caps(**overrides):
    return dict(dict(authorized=True, native_available=True,
                     julia_available=False, confirmation_required=False,
                     observed_head="a"*40), **overrides)

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "state.sqlite"
        self.store = WorkStore(self.path)
        self.key = order()["operationKey"]

    def submit_order(self, packet, *, authorized, required_checks=("verify",), require_change=True):
        return self.store.submit(packet, authorized=authorized,
                                 required_checks=required_checks, require_change=require_change)

    def test_policy_persisted_and_cannot_be_weakened(self):
        a = self.submit_order(order(), authorized=True, required_checks=["security", "verify"])
        self.assertEqual(a["packet"]["verificationPolicy"]["requiredChecks"], ["security", "verify"])
        self.assertEqual(self.submit_order(order(), authorized=True, required_checks=["verify", "security"]), a)
        for changes in (dict(required_checks=["verify"]), dict(required_checks=["security","verify"], require_change=False)):
            with self.subTest(changes=changes), self.assertRaises(Conflict):
                self.submit_order(order(), authorized=True, **changes)
        self.assertEqual(WorkStore(self.path).read(self.key), a)

    def test_invalid_policy_rejected_without_write(self):
        for checks in ([], ["verify","verify"], [""], "verify"):
            with self.subTest(checks=checks), self.assertRaises(EvidenceError):
                self.submit_order(order(), authorized=True, required_checks=checks)
        with self.assertRaises(KeyError):
            self.store.read(self.key)

    def test_pinned_policy_requires_all_ci_checks(self):
        a = self.submit_order(order(), authorized=True, required_checks=["verify","security"])
        p = self.store.reserve(self.key, a["version"], **caps())
        o = {k:p["packet"][k] for k in ("orderId","sessionId","taskId","operationKey",
                                       "repository","branch","head","revision")}
        o.update(attempt=1,workId="W1",status="SUCCEEDED",resultHead="b"*40)
        v = self.store.monitor(self.key, p["version"], o, authenticated=True)
        proof = dict(o, branchHead="b"*40, scopeVerified=True, ancestryVerified=True,
                     criteria=[dict(index=0, passed=True, ref="test:1")],
                     checks=[dict(name="verify", head="b"*40, status="success", ref="ci:1")])
        with self.assertRaises(EvidenceError):
            self.store.verify(self.key, v["version"], proof, authenticated=True)
        self.assertEqual(self.store.read(self.key), v)
        proof["checks"].append(dict(name="security",head="b"*40,status="success",ref="ci:2"))
        self.assertEqual(self.store.verify(self.key, v["version"], proof, authenticated=True)
                         ["packet"]["state"], "VERIFIED")

    def submit(self):
        return self.submit_order(order(), authorized=True)

    def test_persistence(self):
        initial = self.submit()
        self.assertEqual(WorkStore(self.path).read(self.key), initial)

    def test_idempotent_submission(self):
        initial = self.submit()
        self.assertEqual(self.submit(), initial)
        self.assertEqual(len(self.store.events(self.key)), 1)

    def test_identity_conflict(self):
        self.submit()
        with self.assertRaises(Conflict):
            self.submit_order(order(scope="different scope"), authorized=True)

    def test_unauthorized_duplicate(self):
        self.submit()
        with self.assertRaises(PermissionError):
            self.submit_order(order(), authorized=False)

    def test_cas_conflict(self):
        initial = self.submit()
        self.store.reserve(self.key, initial["version"], **caps())
        with self.assertRaises(Conflict):
            WorkStore(self.path).reserve(self.key, initial["version"], **caps())

    def test_missing_capability_no_attempt(self):
        initial = self.submit()
        result = self.store.reserve(self.key, initial["version"],
                                    **caps(native_available=False))
        self.assertEqual(result["packet"]["attempts"], 0)

    def test_confirmation_does_not_dispatch(self):
        initial = self.submit()
        launch = Mock()
        result = self.store.dispatch(self.key, initial["version"], launch,
                                     **caps(confirmation_required=True))
        launch.assert_not_called()
        self.assertEqual(result["packet"]["state"], "AWAIT_PLATFORM_CONFIRMATION")

    def test_persist_before_call_and_no_replay(self):
        initial = self.submit()
        def launch(packet):
            self.assertEqual(self.store.read(self.key)["packet"], packet)
            self.assertEqual(packet["state"], "DISPATCH_PENDING")
        callback = Mock(side_effect=launch)
        result = self.store.dispatch(self.key, initial["version"], callback, **caps())
        self.store.dispatch(self.key, result["version"], callback, **caps())
        callback.assert_called_once()

    def test_exception_preserves_pending(self):
        initial = self.submit()
        callback = Mock(side_effect=TimeoutError("secret details"))
        with self.assertRaises(TimeoutError):
            self.store.dispatch(self.key, initial["version"], callback, **caps())
        self.assertEqual(self.store.read(self.key)["packet"]["state"], "DISPATCH_PENDING")
        self.assertEqual(len(self.store.events(self.key)), 2)

    def test_recovery_requires_authoritative_absence(self):
        initial = self.submit()
        p = self.store.reserve(self.key, initial["version"], **caps())
        r = self.store.recover(self.key, p["version"], probe=lambda packet: "UNKNOWN", authorized=True)
        self.assertEqual(r, p)
        r = self.store.recover(self.key, p["version"], probe=lambda packet: "ABSENT", authorized=True)
        self.assertEqual(r["packet"]["state"], "HANDOFF_READY")
        self.assertEqual(r["packet"]["attempts"], 1)

    def test_recovery_cannot_race_live_dispatch(self):
        initial = self.submit()
        probe = Mock(return_value="ABSENT")
        def launch(packet):
            record = self.store.read(self.key)
            with self.assertRaises(ResourceBusy):
                WorkStore(self.path).recover(self.key, record["version"],
                                             probe=probe, authorized=True)
        result = self.store.dispatch(self.key, initial["version"], launch, **caps())
        probe.assert_not_called()
        self.assertEqual(result["packet"]["state"], "DISPATCH_PENDING")

    def test_stale_version_skips_probe(self):
        initial = self.submit()
        self.store.reserve(self.key, initial["version"], **caps())
        probe = Mock(return_value="ABSENT")
        with self.assertRaises(Conflict):
            self.store.recover(self.key, initial["version"], probe=probe, authorized=True)
        probe.assert_not_called()

    def test_unauthorized_recovery_skips_probe(self):
        initial = self.submit()
        pending = self.store.reserve(self.key, initial["version"], **caps())
        probe = Mock(return_value="ABSENT")
        self.assertEqual(self.store.recover(self.key, pending["version"],
                                           probe=probe, authorized=False), pending)
        probe.assert_not_called()

    def test_nonpending_recovery_skips_probe(self):
        initial = self.submit()
        probe = Mock(return_value="ABSENT")
        self.assertEqual(self.store.recover(self.key, initial["version"],
                                           probe=probe, authorized=True), initial)
        probe.assert_not_called()

    def test_probe_error_preserves_pending(self):
        initial = self.submit()
        pending = self.store.reserve(self.key, initial["version"], **caps())
        with self.assertRaises(TimeoutError):
            self.store.recover(self.key, pending["version"],
                               probe=Mock(side_effect=TimeoutError), authorized=True)
        self.assertEqual(self.store.read(self.key), pending)

    def test_monitor_requires_authentication_and_verification(self):
        initial = self.submit()
        p = self.store.reserve(self.key, initial["version"], **caps())
        o = {k:p["packet"][k] for k in ("orderId","sessionId","taskId","operationKey",
                                       "repository","branch","head","revision")}
        o.update(attempt=1,workId="W1",status="SUCCEEDED",resultHead="b"*40)
        with self.assertRaises(PermissionError):
            self.store.monitor(self.key, p["version"], o, authenticated=False)
        v = self.store.monitor(self.key, p["version"], o, authenticated=True)
        self.assertEqual(v["packet"]["state"], "VERIFY_PENDING")
        with self.assertRaises(TypeError):
            self.store.monitor(self.key, v["version"], o, authenticated=True,
                               verified_head="b"*40, criteria_verified=True)
        proof = dict(o, branchHead="b"*40, scopeVerified=True, ancestryVerified=True,
                     criteria=[dict(index=0, passed=True, ref="test:1")],
                     checks=[dict(name="verify", head="b"*40, status="success", ref="ci:1")])
        with self.assertRaises(PermissionError):
            self.store.verify(self.key, v["version"], proof, authenticated=False)
        with self.assertRaises(TypeError):
            self.store.verify(self.key, v["version"], proof, authenticated=True,
                              required_checks=["different"])
        self.assertEqual(self.store.read(self.key), v)
        verified = self.store.verify(self.key, v["version"], proof, authenticated=True)
        self.assertEqual(verified["packet"]["state"], "VERIFIED")
        self.assertTrue(self.store.report(self.key)["verified"])
        self.assertEqual(WorkStore(self.path).report(self.key)["verifiedCommit"], "b"*40)
        with self.assertRaises(Conflict):
            self.store.verify(self.key, v["version"], proof, authenticated=True)

    def test_stale_head_blocks_dispatch_without_callback(self):
        initial = self.submit()
        launch = Mock()
        with self.assertRaises(Conflict):
            self.store.dispatch(self.key, initial["version"], launch,
                                **caps(observed_head="b"*40))
        launch.assert_not_called()
        self.assertEqual(self.store.read(self.key), initial)

    def test_invalid_head_rejected(self):
        initial = self.submit()
        with self.assertRaises(ValueError):
            self.store.reserve(self.key, initial["version"], **caps(observed_head=None))

    def test_branch_gate_across_sessions(self):
        first = self.submit()
        self.store.reserve(self.key, first["version"], **caps())
        key2 = "another-operation"
        second = self.submit_order(order(operationKey=key2, sessionId="session-b",
                                         repository="OWNER/REPO"), authorized=True)
        with self.assertRaises(Conflict):
            WorkStore(self.path).reserve(key2, second["version"], **caps())
        self.assertEqual(self.store.read(key2), second)

    def test_branch_gate_does_not_block_independent_branch(self):
        first = self.submit()
        self.store.reserve(self.key, first["version"], **caps())
        key2 = "independent-branch"
        second = self.submit_order(order(operationKey=key2, branch="feature"),
                                   authorized=True)
        self.assertEqual(self.store.reserve(key2, second["version"], **caps())
                         ["packet"]["state"], "DISPATCH_PENDING")

    def test_branch_gate_released_after_confirmed_absence(self):
        first = self.submit()
        p = self.store.reserve(self.key, first["version"], **caps())
        self.store.recover(self.key, p["version"], probe=lambda p: "ABSENT",
                           authorized=True)
        key2 = "new-operation"
        second = self.submit_order(order(operationKey=key2), authorized=True)
        self.assertEqual(self.store.reserve(key2, second["version"], **caps())
                         ["packet"]["state"], "DISPATCH_PENDING")

    def failed_fixture(self):
        from autopilot.work_orchestration import IDENTITY
        initial = self.submit()
        pending = self.store.reserve(self.key, initial["version"], **caps())
        o = {k:pending["packet"][k] for k in IDENTITY}
        o.update(attempt=1,workId="W1",status="FAILED")
        failed = self.store.monitor(self.key,pending["version"],o,authenticated=True)
        proof = dict(o,branchHead="a"*40,terminalConfirmed=True,
                     effectsReconciled=True,scopeVerified=True,ref="audit:1")
        return failed,proof

    def test_failed_branch_quarantined_until_independent_reconciliation(self):
        failed,proof = self.failed_fixture()
        key2="after-failure"
        second=self.submit_order(order(operationKey=key2),authorized=True)
        with self.assertRaises(Conflict):
            self.store.reserve(key2,second["version"],**caps())
        for changes in (dict(terminalConfirmed=False),dict(effectsReconciled=False),
                        dict(scopeVerified=False),dict(attempt=2),dict(branchHead="b"*40),
                        dict(workId="other"),dict(ref="")):
            with self.subTest(changes=changes),self.assertRaises(EvidenceError):
                self.store.reconcile_failed(self.key,failed["version"],dict(proof,**changes),
                                            observed_head="a"*40,authenticated=True)
        with self.assertRaises(PermissionError):
            self.store.reconcile_failed(self.key,failed["version"],proof,
                                        observed_head="a"*40,authenticated=False)
        self.assertEqual(self.store.read(self.key),failed)
        final=self.store.reconcile_failed(self.key,failed["version"],proof,
                                         observed_head="a"*40,authenticated=True)
        self.assertEqual(final["packet"]["state"],"FAILED")
        self.assertFalse(self.store.report(self.key)["verified"])
        self.assertEqual(WorkStore(self.path).reserve(key2,second["version"],**caps())
                         ["packet"]["state"],"DISPATCH_PENDING")

    def test_failed_branch_does_not_block_independent_branch(self):
        self.failed_fixture()
        other=self.submit_order(order(operationKey="other",branch="feature"),authorized=True)
        self.assertEqual(self.store.reserve("other",other["version"],**caps())
                         ["packet"]["state"],"DISPATCH_PENDING")

    def test_failure_reconciliation_stale_version_rejected(self):
        failed,proof=self.failed_fixture()
        with self.assertRaises(Conflict):
            self.store.reconcile_failed(self.key,failed["version"]-1,proof,
                                        observed_head="a"*40,authenticated=True)

    def test_legacy_missing_policy_cannot_dispatch(self):
        import json, sqlite3
        initial=self.submit()
        old=initial["packet"].copy()
        del old["verificationPolicy"]
        with sqlite3.connect(str(self.path)) as db:
            db.execute("UPDATE work SET packet=? WHERE key=?",(json.dumps(old),self.key))
        launch=Mock()
        with self.assertRaises(EvidenceError):
            self.store.dispatch(self.key,initial["version"],launch,**caps())
        launch.assert_not_called()
        self.assertEqual(self.store.read(self.key)["packet"]["state"],"HANDOFF_READY")

    def test_scoped_queue_preserves_insertion_order(self):
        self.submit()
        for key in ("next", "last"):
            self.submit_order(order(operationKey=key), authorized=True)
        self.submit_order(order(operationKey="hidden", sessionId="other"),
                          authorized=True)
        rows = self.store.session_queue(repository="OWNER/REPO", branch="dev",
                                        session_id="session-a", authorized=True)
        self.assertEqual([r["operationKey"] for r in rows], [self.key, "next", "last"])
        self.assertNotIn("fix UI", str(rows))
        self.assertNotIn("hidden", str(rows))

    def test_queue_requires_explicit_authorization(self):
        self.submit()
        for flag in (False, 1, None):
            with self.subTest(flag=flag), self.assertRaises(PermissionError):
                self.store.session_queue(repository="owner/repo", branch="dev",
                                         session_id="session-a", authorized=flag)

    def test_queue_reuses_legacy_literal_resource_validation(self):
        self.submit()
        for repo, branch in (("owner/..", "dev"), ("owner/repo", "HEAD"), ("owner/repo", "a..b"),
                             ("owner/repo", "-bad"), ("owner/repo", "a.lock")):
            with self.subTest(repo=repo, branch=branch), self.assertRaises(ValueError):
                self.store.session_queue(repository=repo, branch=branch,
                                         session_id="session-a", authorized=True)

    def test_events_do_not_expose_scope_or_session(self):
        self.submit()
        events = str(self.store.events(self.key))
        self.assertNotIn("fix UI", events)
        self.assertNotIn("session-a", events)

if __name__ == "__main__":
    unittest.main()


class DurableWatchdogTests(unittest.TestCase):
    setUp = StoreTests.setUp
    submit = StoreTests.submit
    submit_order = StoreTests.submit_order
    def test_watchdog_snapshot_survives_reopen(self):
        initial=self.submit()
        pending=self.store.reserve(self.key,initial["version"],**caps())
        start="2026-12-06T14:00:00Z"
        self.store.observe_watchdog(self.key,pending["version"],observed_at=start,authorized=True)
        reopened=WorkStore(self.path)
        result=reopened.observe_watchdog(self.key,pending["version"],
                   observed_at="2026-12-06T14:02:00Z",authorized=True)
        self.assertEqual((result["action"],result["idleSeconds"]),("RECONCILE_DISPATCH",120))
        self.assertTrue(result["watchdogPersisted"])
        self.assertEqual(reopened.read(self.key),pending)
        self.assertEqual(len(reopened.events(self.key)),2)

    def test_watchdog_preserves_deadline_and_provider_embargo(self):
        from autopilot.time_budget import start_budget
        initial=self.submit()
        pending=self.store.reserve(self.key,initial["version"],**caps())
        start="2026-12-06T14:00:00Z"
        budget=start_budget(start,minutes=45)
        self.store.observe_watchdog(self.key,pending["version"],observed_at=start,
                   authorized=True,time_budget=budget,rate_limited=True,
                   retry_at="2026-12-06T14:04:00Z")
        reopened=WorkStore(self.path)
        result=reopened.observe_watchdog(self.key,pending["version"],authorized=True,
                   observed_at="2026-12-06T14:02:00Z")
        self.assertEqual(result["action"],"WAIT_RETRY_AFTER")
        self.assertEqual(result["delaySeconds"],120)
        self.assertEqual(result["time"]["budget"]["deadlineAt"],budget["deadlineAt"])
        with self.assertRaises(Conflict):
            reopened.observe_watchdog(self.key,pending["version"],authorized=True,
                       observed_at="2026-12-06T14:02:00Z",time_budget=start_budget(start,minutes=60))
        result=reopened.observe_watchdog(self.key,pending["version"],authorized=True,
                   observed_at="2026-12-06T14:45:00Z")
        self.assertEqual(result["action"],"TIME_END")

    def test_watchdog_rejects_stale_version_and_clock_regression(self):
        initial=self.submit()
        pending=self.store.reserve(self.key,initial["version"],**caps())
        start="2026-12-06T14:00:00Z"
        with self.assertRaises(Conflict):
            self.store.observe_watchdog(self.key,initial["version"],observed_at=start,authorized=True)
        first=self.store.observe_watchdog(self.key,pending["version"],observed_at=start,authorized=True)
        with self.assertRaises(PermissionError):
            self.store.observe_watchdog(self.key,pending["version"],observed_at=start,authorized=False)
        second=self.store.observe_watchdog(self.key,pending["version"],authorized=True,
                   observed_at="2026-12-06T13:59:59Z")
        self.assertEqual(second["action"],"CLOCK_REGRESSED")
        self.assertEqual(second["snapshot"],first["snapshot"])


    def test_unknown_embargo_cannot_erase_known_later_floor(self):
        initial=self.submit()
        pending=self.store.reserve(self.key,initial["version"],**caps())
        start="2026-12-06T14:00:00Z"
        self.store.observe_watchdog(self.key,pending["version"],observed_at=start,
                   authorized=True,rate_limited=True,retry_at="2026-12-06T14:10:00Z")
        unknown=self.store.observe_watchdog(self.key,pending["version"],observed_at=start,
                   authorized=True,rate_limited=True)
        self.assertEqual(unknown["action"],"OBSERVE_RETRY_AFTER")
        result=WorkStore(self.path).observe_watchdog(self.key,pending["version"],
                   observed_at="2026-12-06T14:02:00Z",authorized=True,
                   rate_limited=True,retry_at="2026-12-06T14:03:00Z")
        self.assertEqual(result["action"],"WAIT_RETRY_AFTER")
        self.assertEqual(result["delaySeconds"],480)
