import tempfile
import unittest
from pathlib import Path
from autopilot.local_coordinator import LocalCoordinator, CoordinatorConflict


class SessionRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "coordinator.sqlite"
        self.store = LocalCoordinator(self.path)

    def register(self, **kw):
        return self.store.register_session(**{
            "repository": "Owner/Repo", "branch": "dev", "session_id": "session-a",
            "worker_id": "worker-a", "authorized": True, **kw})

    def test_registration_is_idempotent_after_restart(self):
        key = self.register()
        self.store = LocalCoordinator(self.path)
        self.assertEqual(self.register(repository="owner/repo"), key)
        self.assertEqual(self.store.session(key, worker_id="worker-a", authorized=True),
                         {"sessionKey": key, "repository": "owner/repo", "branch": "dev"})

    def test_worker_binding_cannot_change(self):
        key = self.register()
        with self.assertRaises(CoordinatorConflict):
            self.register(worker_id="worker-b")
        with self.assertRaises(PermissionError):
            self.store.session(key, worker_id="worker-b", authorized=True)

    def test_sessions_are_isolated_by_scope_and_logical_identity(self):
        first = self.register()
        for options in ({"repository": "owner/other"}, {"branch": "Dev"},
                        {"session_id": "session-b"}):
            self.assertNotEqual(first, self.register(**options))

    def test_explicit_authorization_and_invalid_scope(self):
        with self.assertRaises(PermissionError):
            self.register(authorized=False)
        with self.assertRaises(ValueError):
            self.register(authorized=1)
        for options in ({"repository": "owner/.."}, {"branch": "a..b"},
                        {"worker_id": ""}, {"session_id": ""}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.register(**options)

    def test_private_database_and_directory_required(self):
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            LocalCoordinator(self.path)
        shared = Path(self.temp.name) / "shared"
        shared.mkdir(mode=0o755)
        with self.assertRaises(ValueError):
            LocalCoordinator(shared / "other.sqlite")

class TaskRegistryTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register
    # These are isolated local workers sharing one SQLite database.
    def task_record(self, **kw):
        key = self.register()
        return self.store.register_task(key, **{
            "worker_id": "worker-a", "task_id": "task-a", "operation_key": "op-a",
            "head": "a"*40, "authorized": True, **kw})

    def claim(self, task_key, **kw):
        return self.store.claim(self.register(), task_key, **{
            "worker_id": "worker-a", "expected_revision": 0,
            "observed_head": "a"*40, "authorized": True, **kw})

    def test_task_registration_and_operation_deduplication(self):
        a = self.task_record()
        self.assertEqual(self.task_record(), a)
        for kw in ({"task_id": "another"}, {"operation_key": "other"},
                   {"head": "b"*40}):
            with self.subTest(kw=kw), self.assertRaises(CoordinatorConflict):
                self.task_record(**kw)

    def test_task_read_and_dependencies_are_scoped(self):
        a = self.task_record()
        other = self.register(repository="owner/other")
        with self.assertRaises(KeyError):
            self.store.task(other, a["taskKey"], worker_id="worker-a", authorized=True)
        with self.assertRaises(KeyError):
            self.store.register_task(other, worker_id="worker-a", task_id="other",
                operation_key="other", head="a"*40, dependencies=[a["taskKey"]],
                authorized=True)

    def test_dependency_must_be_verified_before_claim(self):
        a = self.task_record()
        b = self.task_record(task_id="task-b", operation_key="op-b",
                             dependencies=[a["taskKey"]])
        with self.assertRaisesRegex(CoordinatorConflict, "Dependency"):
            self.claim(b["taskKey"])

    def test_claim_requires_fresh_head_revision_and_authorization(self):
        a = self.task_record()
        for kw in ({"observed_head": "b"*40}, {"expected_revision": 1}):
            with self.subTest(kw=kw), self.assertRaises(CoordinatorConflict):
                self.claim(a["taskKey"], **kw)
        with self.assertRaises(PermissionError):
            self.claim(a["taskKey"], authorized=False)
        self.assertEqual(self.claim(a["taskKey"])["attempts"], 1)
        with self.assertRaises(CoordinatorConflict):
            self.claim(a["taskKey"])

    def test_branch_exclusion_and_independent_scope(self):
        a = self.task_record()
        b = self.task_record(task_id="task-b", operation_key="op-b")
        self.claim(a["taskKey"])
        with self.assertRaisesRegex(CoordinatorConflict, "Branch"):
            self.claim(b["taskKey"])
        other = self.register(branch="other")
        q = self.store.register_task(other, worker_id="worker-a", task_id="task-a",
             operation_key="op-other", head="a"*40, authorized=True)
        self.assertEqual(self.store.claim(other, q["taskKey"], worker_id="worker-a",
             expected_revision=0, observed_head="a"*40, authorized=True)["state"], "CLAIMED")

    def test_atomic_claim_one_winner_with_3_6_12_24_local_workers(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        for n in (3, 6, 12, 24):
            with self.subTest(workers=n):
                branch = "workers-" + str(n)
                keys = [self.register(branch=branch, session_id="s-"+str(i),
                                      worker_id="w-"+str(i)) for i in range(n)]
                task = self.store.register_task(keys[0], worker_id="w-0",
                    task_id="shared", operation_key="op-"+str(n),
                    head="a"*40, authorized=True)
                start = Barrier(n)
                def contend(i):
                    local = LocalCoordinator(self.path)
                    start.wait(timeout=20)
                    try:
                        local.claim(keys[i], task["taskKey"], worker_id="w-"+str(i),
                            expected_revision=0, observed_head="a"*40, authorized=True)
                        return "won"
                    except CoordinatorConflict:
                        return "conflict"
                with ThreadPoolExecutor(max_workers=n) as pool:
                    results = list(pool.map(contend, range(n)))
                self.assertEqual(results.count("won"), 1)
                self.assertEqual(results.count("conflict"), n-1)
                observed=self.store.task(keys[0],task["taskKey"],worker_id="w-0",authorized=True)
                self.assertEqual(observed["attempts"],1)
                self.assertEqual(observed["state"],"CLAIMED")
                self.assertEqual(observed["lease"]["generation"],1)

class ClaimLifecycleTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim

    def verifier(self):
        return self.register(session_id="verify", worker_id="worker-v")

    def submit(self, task_key, **kw):
        return self.store.submit_result(self.register(), task_key, **{
            "worker_id": "worker-a", "expected_revision": 1,
            "result_head": "b"*40, "generation": 1, "authorized": True, **kw})

    def verify(self, task_key, **kw):
        return self.store.verify_result(self.verifier(), task_key, **{
            "worker_id": "worker-v", "expected_revision": 2,
            "observed_commit": "b"*40, "observed_head": "b"*40,
            "content_match": True, "diff_in_scope": True, "ci_head": "b"*40,
            "ci_status": "success", "executor_stopped": True, "evidence_id": "proof", "authorized": True,
            "authenticated": True, **kw})

    def absence(self, task_key, **kw):
        return self.store.reconcile_absence(self.verifier(), task_key, **{
            "worker_id": "worker-v", "expected_revision": 1,
            "observed_head": "a"*40, "effect_absent": True, "executor_stopped": True,
            "evidence_id": "absence-" + task_key + "-" + str(kw.get("expected_revision", 1)), "authorized": True,
            "authenticated": True, **kw})

    def test_submit_does_not_complete_and_verify_releases_branch(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.assertEqual(self.submit(a["taskKey"])["state"], "VERIFY")
        b = self.task_record(task_id="next", operation_key="next",
                             head="b"*40, dependencies=[a["taskKey"]])
        with self.assertRaises(CoordinatorConflict):
            self.claim(b["taskKey"], observed_head="b"*40)
        self.assertEqual(self.verify(a["taskKey"])["state"], "DONE")
        self.assertEqual(self.claim(b["taskKey"], observed_head="b"*40)["state"], "CLAIMED")

    def test_result_rejects_stale_revision_noop_and_other_owner(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        for kw in ({"result_head": "a"*40}, {"expected_revision": 0}):
            with self.subTest(kw=kw), self.assertRaises(CoordinatorConflict):
                self.submit(a["taskKey"], **kw)
        with self.assertRaises(PermissionError):
            self.store.submit_result(self.verifier(), a["taskKey"], worker_id="worker-v",
                expected_revision=1, generation=1, result_head="b"*40, authorized=True)

    def test_incomplete_or_stale_verification_retains_claim(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.submit(a["taskKey"])
        for kw in ({"ci_status": "pending"}, {"ci_head": "a"*40},
                   {"observed_head": "c"*40}, {"diff_in_scope": False},
                   {"content_match": False}):
            with self.subTest(kw=kw), self.assertRaises(CoordinatorConflict):
                self.verify(a["taskKey"], **kw)
        with self.assertRaises(PermissionError):
            self.verify(a["taskKey"], authenticated=False)
        self.assertEqual(self.store.task(self.register(), a["taskKey"],
            worker_id="worker-a", authorized=True)["state"], "VERIFY")

    def test_same_worker_other_session_is_not_independent(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.submit(a["taskKey"])
        alias = self.register(session_id="alias")
        with self.assertRaises(PermissionError):
            self.store.verify_result(alias, a["taskKey"], worker_id="worker-a",
                expected_revision=2, observed_commit="b"*40, observed_head="b"*40,
                content_match=True, diff_in_scope=True, ci_head="b"*40,
                ci_status="success", executor_stopped=True, evidence_id="proof", authorized=True, authenticated=True)

    def test_quarantine_survives_restart_and_requires_absence(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.store.quarantine(self.register(), a["taskKey"], worker_id="worker-a",
                              expected_revision=1, authorized=True)
        self.store = LocalCoordinator(self.path)
        b = self.task_record(task_id="next", operation_key="next")
        with self.assertRaisesRegex(CoordinatorConflict, "Branch"):
            self.claim(b["taskKey"])
        for kw in ({"effect_absent": False}, {"observed_head": "b"*40}):
            with self.subTest(kw=kw), self.assertRaises(CoordinatorConflict):
                self.absence(a["taskKey"], expected_revision=2, **kw)
        result = self.absence(a["taskKey"], expected_revision=2)
        self.assertEqual((result["state"], result["attempts"]), ("READY", 1))

    def test_attempt_ceiling_and_stale_recovery(self):
        a = self.task_record()
        key = a["taskKey"]
        for n in range(3):
            claim = self.claim(key, expected_revision=n*2)
            result = self.absence(key, expected_revision=claim["revision"])
            self.assertEqual(result["attempts"], n+1)
            with self.assertRaises(CoordinatorConflict):
                self.absence(key, expected_revision=claim["revision"])
        self.assertEqual(result["state"], "BLOCKED")
        with self.assertRaises(CoordinatorConflict):
            self.claim(key, expected_revision=result["revision"])

class LeaseTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim
    verifier = ClaimLifecycleTests.verifier
    absence = ClaimLifecycleTests.absence

    def fake_clock(self):
        self.now = 1_000_000_000
        self.store = LocalCoordinator(self.path, clock_ns=lambda: self.now)

    def test_claim_persists_lease_and_generation(self):
        self.fake_clock()
        a = self.task_record()
        lease = self.claim(a["taskKey"], lease_seconds=10)["lease"]
        self.assertEqual(lease, {"generation": 1, "attempt": 1,
            "issuedNs": self.now, "heartbeatNs": self.now,
            "expiresNs": self.now+10*10**9})
        import sqlite3
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT generation,expires_ns FROM task_leases").fetchone(),
                             (1, lease["expiresNs"]))

    def test_generation_monotonic_across_tasks_and_restarts(self):
        self.fake_clock()
        a = self.task_record()
        first = self.claim(a["taskKey"])["lease"]["generation"]
        self.absence(a["taskKey"])
        self.store = LocalCoordinator(self.path, clock_ns=lambda: self.now)
        second = self.claim(a["taskKey"], expected_revision=2)["lease"]["generation"]
        self.absence(a["taskKey"], expected_revision=3)
        b = self.task_record(task_id="next", operation_key="next")
        third = self.claim(b["taskKey"])["lease"]["generation"]
        self.assertEqual((first, second, third), (1, 2, 3))

    def test_bad_lease_duration_does_not_consume_attempt(self):
        a = self.task_record()
        for seconds in (0, 3601, True, 2.5):
            with self.subTest(seconds=seconds), self.assertRaises(ValueError):
                self.claim(a["taskKey"], lease_seconds=seconds)
        self.assertEqual(self.claim(a["taskKey"])["attempts"], 1)

    def test_clock_rollback_rejects_claim_without_consuming_attempt(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"])
        self.absence(a["taskKey"])
        self.now -= 1
        with self.assertRaisesRegex(CoordinatorConflict, "clock regressed"):
            self.claim(a["taskKey"], expected_revision=2)
        self.now += 1
        self.assertEqual(self.claim(a["taskKey"], expected_revision=2)["attempts"], 2)

    def test_independent_branch_has_independent_generation(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"])
        other = self.register(branch="other")
        b = self.store.register_task(other, worker_id="worker-a", task_id="other",
            operation_key="other", head="a"*40, authorized=True)
        self.assertEqual(self.store.claim(other, b["taskKey"], worker_id="worker-a",
            expected_revision=0, observed_head="a"*40, authorized=True)["lease"]["generation"], 1)

    def heartbeat(self, key, **kw):
        return self.store.heartbeat(self.register(), key, **{
            "worker_id": "worker-a", "expected_revision": 1, "generation": 1,
            "lease_seconds": 10, "authorized": True, **kw})

    def inspect(self, key, **kw):
        return self.store.inspect_claim(self.verifier(), key, **{
            "worker_id": "worker-v", "expected_revision": 1,
            "authorized": True, **kw})

    def test_heartbeat_renews_without_incrementing_attempt_or_generation(self):
        self.fake_clock()
        a = self.task_record()
        first = self.claim(a["taskKey"], lease_seconds=10)
        self.now += 5*10**9
        result = self.heartbeat(a["taskKey"])
        self.assertEqual((result["revision"], result["attempts"]), (2,1))
        self.assertEqual(result["lease"]["generation"], first["lease"]["generation"])
        self.assertEqual(result["lease"]["expiresNs"], self.now+10*10**9)
        self.assertEqual(result["lease"]["heartbeatNs"], self.now)

    def test_heartbeat_never_shortens_deadline_and_has_fixed_upper_bound(self):
        self.fake_clock()
        a = self.task_record()
        first = self.claim(a["taskKey"], lease_seconds=100)
        self.now += 5*10**9
        result = self.heartbeat(a["taskKey"], lease_seconds=1)
        self.assertEqual(result["lease"]["expiresNs"], first["lease"]["expiresNs"])
        result = self.heartbeat(a["taskKey"], expected_revision=2, lease_seconds=3600)
        self.assertEqual(result["lease"]["expiresNs"],
                         first["lease"]["issuedNs"]+3600*10**9)

    def test_expired_heartbeat_quarantines_at_boundary_without_releasing_branch(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"], lease_seconds=10)
        self.now += 10*10**9
        result = self.heartbeat(a["taskKey"])
        self.assertEqual((result["state"], result["attempts"]), ("QUARANTINED",1))
        b = self.task_record(task_id="next", operation_key="next")
        with self.assertRaisesRegex(CoordinatorConflict, "Branch"):
            self.claim(b["taskKey"])
        with self.assertRaises(CoordinatorConflict):
            self.heartbeat(a["taskKey"], expected_revision=2)

    def test_inspection_quarantines_expired_claim_and_retains_generation(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"], lease_seconds=10)
        self.now += 9*10**9
        self.assertEqual(self.inspect(a["taskKey"])["state"], "CLAIMED")
        self.now += 10**9
        q = self.inspect(a["taskKey"])
        self.assertEqual(q["state"], "QUARANTINED")
        self.assertEqual(q["lease"]["generation"], 1)
        self.store = LocalCoordinator(self.path, clock_ns=lambda: self.now)
        self.assertEqual(self.inspect(a["taskKey"], expected_revision=2)["state"],
                         "QUARANTINED")

    def test_stale_heartbeat_revision_and_generation_rejected(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"])
        for kw in ({"generation": 2}, {"expected_revision": 0}):
            with self.subTest(kw=kw), self.assertRaises(CoordinatorConflict):
                self.heartbeat(a["taskKey"], **kw)
        with self.assertRaises(PermissionError):
            self.heartbeat(a["taskKey"], authorized=False)
        self.assertEqual(self.inspect(a["taskKey"])["revision"], 1)

    def test_clock_rollback_after_successful_inspection_is_rejected(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"])
        self.now += 10**9
        self.inspect(a["taskKey"])
        self.now -= 1
        with self.assertRaisesRegex(CoordinatorConflict, "clock regressed"):
            self.heartbeat(a["taskKey"])

    def test_legacy_claim_without_lease_is_quarantined_not_reissued(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"])
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM task_leases")
        q = self.inspect(a["taskKey"])
        self.assertEqual(q["state"], "QUARANTINED")
        self.assertIsNone(q["lease"])

    submit = ClaimLifecycleTests.submit
    verify = ClaimLifecycleTests.verify

    def guard(self, key, **kw):
        return self.store.check_fence(self.register(), key, **{
            "worker_id": "worker-a", "expected_revision": 1, "generation": 1,
            "observed_head": "a"*40, "authorized": True, **kw})

    def present(self, key, **kw):
        return self.store.reconcile_present(self.verifier(), key, **{
            "worker_id": "worker-v", "expected_revision": 2,
            "observed_commit": "b"*40, "observed_head": "b"*40,
            "executor_stopped": True, "evidence_id": "late-receipt",
            "authorized": True, "authenticated": True, **kw})

    def test_guard_rejects_stale_generation_and_changed_head(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"])
        self.assertTrue(self.guard(a["taskKey"])["allowedLocally"])
        self.assertFalse(self.guard(a["taskKey"], observed_head="b"*40)["allowedLocally"])
        with self.assertRaises(CoordinatorConflict):
            self.guard(a["taskKey"], generation=2)

    def test_guard_expiry_persists_quarantine_even_after_clock_rollback(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"], lease_seconds=1)
        self.now += 10**9
        self.assertEqual(self.guard(a["taskKey"])["reason"], "LEASE_EXPIRED")
        self.now -= 1
        self.assertEqual(self.store.task(self.register(), a["taskKey"],
            worker_id="worker-a", authorized=True)["state"], "QUARANTINED")
        with self.assertRaises(CoordinatorConflict):
            self.guard(a["taskKey"], expected_revision=2)

    def test_owner_submit_cannot_bypass_fence_or_expiry(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"], lease_seconds=1)
        with self.assertRaises(CoordinatorConflict):
            self.submit(a["taskKey"], generation=2)
        self.now += 10**9
        q = self.submit(a["taskKey"])
        self.assertEqual(q["state"], "QUARANTINED")
        with self.assertRaises(CoordinatorConflict):
            self.submit(a["taskKey"], expected_revision=2)

    def test_stale_generation_rejected_after_new_claim_even_with_fresh_revision(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"])
        self.absence(a["taskKey"])
        self.claim(a["taskKey"], expected_revision=2)
        with self.assertRaises(CoordinatorConflict):
            self.submit(a["taskKey"], expected_revision=3, generation=1)
        self.assertEqual(self.submit(a["taskKey"], expected_revision=3,
                                    generation=2)["state"], "VERIFY")

    def test_late_commit_requires_independent_adoption_then_ci(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"], lease_seconds=1)
        self.now += 10**9
        self.inspect(a["taskKey"])
        for kw in ({"executor_stopped": False}, {"observed_head": "c"*40},
                   {"observed_commit": "a"*40, "observed_head": "a"*40}):
            with self.subTest(kw=kw), self.assertRaises(CoordinatorConflict):
                self.present(a["taskKey"], **kw)
        self.assertEqual(self.present(a["taskKey"])["state"], "VERIFY")
        with self.assertRaises(CoordinatorConflict):
            self.verify(a["taskKey"], expected_revision=3, ci_status="pending")
        self.assertEqual(self.verify(a["taskKey"], expected_revision=3)["state"], "DONE")

    def test_absence_without_stopped_executor_never_releases_branch(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"])
        with self.assertRaises(CoordinatorConflict):
            self.absence(a["taskKey"], executor_stopped=False)
        b = self.task_record(task_id="next", operation_key="next")
        with self.assertRaisesRegex(CoordinatorConflict, "Branch"):
            self.claim(b["taskKey"])

    def test_heartbeat_revision_must_be_used_for_result(self):
        self.fake_clock()
        a = self.task_record()
        self.claim(a["taskKey"])
        self.heartbeat(a["taskKey"])
        with self.assertRaises(CoordinatorConflict):
            self.submit(a["taskKey"])
        self.assertEqual(self.submit(a["taskKey"], expected_revision=2)["state"], "VERIFY")

class ConflictPlanningTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim
    verifier = ClaimLifecycleTests.verifier
    absence = ClaimLifecycleTests.absence

    def replan(self, key, **kw):
        return self.store.replan_ready(self.register(), key, **{
            "worker_id": "worker-a", "expected_revision": 0,
            "expected_head": "a"*40, "observed_head": "b"*40,
            "evidence_id": "checked-diff", "authorized": True,
            "authenticated": True, **kw})

    def test_replan_retains_identity_dependencies_and_attempts(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.absence(a["taskKey"])
        result = self.replan(a["taskKey"], expected_revision=2)
        self.assertEqual((result["taskKey"], result["head"], result["attempts"],
                          result["revision"], result["dependencies"]),
                         (a["taskKey"], "b"*40, 1, 3, []))
        with self.assertRaises(CoordinatorConflict):
            self.claim(a["taskKey"], expected_revision=3)
        self.assertEqual(self.claim(a["taskKey"], expected_revision=3,
                                    observed_head="b"*40)["attempts"], 2)

    def test_replan_rejects_stale_revision_noop_and_occupied_branch(self):
        a = self.task_record()
        for kw in ({"expected_revision": 1}, {"expected_head": "c"*40},
                   {"observed_head": "a"*40}):
            with self.subTest(kw=kw), self.assertRaises(CoordinatorConflict):
                self.replan(a["taskKey"], **kw)
        b = self.task_record(task_id="next", operation_key="next")
        self.claim(b["taskKey"])
        with self.assertRaisesRegex(CoordinatorConflict, "unresolved"):
            self.replan(a["taskKey"])
        with self.assertRaises(PermissionError):
            self.replan(a["taskKey"], authenticated=False)

    def test_wait_graph_reports_dependency_and_branch_blocker(self):
        a = self.task_record()
        b = self.task_record(task_id="next", operation_key="next", dependencies=[a["taskKey"]])
        self.claim(a["taskKey"])
        graph = self.store.wait_graph(self.register(), worker_id="worker-a", authorized=True)
        self.assertEqual(graph["edges"], {b["taskKey"]: [a["taskKey"]]})
        self.assertEqual(graph["cycles"], [])
        self.assertEqual(graph["occupiedBy"], a["taskKey"])

    def test_cycle_diagnostics_are_deterministic_and_nonrecursive(self):
        from autopilot.local_coordinator import _wait_cycles
        self.assertEqual(_wait_cycles({"b":["a"], "a":["b"], "c":["c"], "d":["a"]}),
                         [["a","b"],["c"]])
        chain = {str(i): [str(i+1)] for i in range(2500)}
        self.assertEqual(_wait_cycles(chain), [])

    def test_replan_history_survives_restart_and_receipt_reuse_fails(self):
        a = self.task_record()
        self.replan(a["taskKey"])
        self.store = LocalCoordinator(self.path)
        with self.assertRaisesRegex(CoordinatorConflict, "consumed"):
            self.replan(a["taskKey"], expected_revision=1, expected_head="b"*40,
                        observed_head="c"*40)
        self.replan(a["taskKey"], expected_revision=1, expected_head="b"*40,
                    observed_head="c"*40, evidence_id="second-proof")
        history = self.store.replan_history(self.register(), a["taskKey"],
                                           worker_id="worker-a", authorized=True)
        self.assertEqual([x["revision"] for x in history], [1,2])
        self.assertEqual([x["newHead"] for x in history], ["b"*40,"c"*40])
        self.assertNotIn("second-proof", str(history))
        with self.assertRaises(PermissionError):
            self.store.replan_history(self.register(), a["taskKey"],
                                      worker_id="worker-a", authorized=False)

class EventLedgerTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim
    verifier = ClaimLifecycleTests.verifier
    absence = ClaimLifecycleTests.absence

    def rows(self):
        import sqlite3
        with sqlite3.connect(self.path) as db:
            return db.execute("SELECT revision,state,attempts,kind FROM task_events ORDER BY seq").fetchall()

    def test_event_ledger_tracks_atomic_state_changes_not_duplicate_reads(self):
        a = self.task_record()
        self.task_record()
        self.claim(a["taskKey"])
        with self.assertRaises(CoordinatorConflict):
            self.claim(a["taskKey"])
        self.absence(a["taskKey"])
        self.assertEqual(self.rows(), [(0,"READY",0,"REGISTER"),
            (1,"CLAIMED",1,"TRANSITION"), (2,"READY",1,"TRANSITION")])

    def test_existing_database_migration_records_only_current_baseline(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TRIGGER task_event_insert")
            db.execute("DROP TRIGGER task_event_update")
            db.execute("DROP TABLE task_events")
            db.execute("DELETE FROM coordinator_meta WHERE name='events-v1'")
        self.store = LocalCoordinator(self.path)
        self.store = LocalCoordinator(self.path)
        self.assertEqual(self.rows(), [(1,"CLAIMED",1,"BASELINE")])
        self.absence(a["taskKey"])
        self.assertEqual(self.rows()[-1], (2,"READY",1,"TRANSITION"))

    def test_event_cursor_is_ordered_scoped_and_restart_safe(self):
        a = self.task_record()
        other = self.register(branch="other")
        self.store.register_task(other, worker_id="worker-a", task_id="other",
            operation_key="other", head="a"*40, authorized=True)
        self.claim(a["taskKey"])
        args = dict(worker_id="worker-a", authorized=True, limit=1)
        first = self.store.events(self.register(), **args)
        self.assertTrue(first["hasMore"])
        self.store = LocalCoordinator(self.path)
        second = self.store.events(self.register(), after=first["nextAfter"], **args)
        self.assertFalse(second["hasMore"])
        self.assertEqual([x["revision"] for x in first["events"]+second["events"]], [0,1])
        self.assertTrue(all(x["taskKey"]==a["taskKey"] for x in second["events"]))
        self.assertEqual(self.store.events(self.register(), after=second["nextAfter"], **args)["events"], [])

    def test_event_page_requires_authorization_and_bounded_cursor(self):
        for kw in ({"after": -1}, {"after": True}, {"limit": 501}, {"limit": 0}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.store.events(self.register(), worker_id="worker-a", authorized=True, **kw)
        with self.assertRaises(PermissionError):
            self.store.events(self.register(), worker_id="worker-a", authorized=False)

    def test_event_history_detects_gap_and_current_state_mismatch(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.absence(a["taskKey"])
        def audit():
            return self.store.audit_event_history(self.register(), a["taskKey"],
                                                worker_id="worker-a", authorized=True)
        self.assertTrue(audit()["historyComplete"])
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM task_events WHERE revision=1")
        self.assertIn("DISCONTINUOUS_HISTORY", audit()["reasons"])
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE task_events SET head=? WHERE revision=2", ("b"*40,))
        self.assertIn("CURRENT_STATE_MISMATCH", audit()["reasons"])

    def test_restart_does_not_replace_deleted_history_with_baseline(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM task_events")
        self.store = LocalCoordinator(self.path)
        result = self.store.audit_event_history(self.register(), a["taskKey"],
                                               worker_id="worker-a", authorized=True)
        self.assertFalse(result["consistent"])
        self.assertFalse(result["historyComplete"])
        self.assertEqual(result["reasons"], ["MISSING_HISTORY"])

    def test_initialized_event_table_cannot_disappear_silently(self):
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TRIGGER task_event_insert")
            db.execute("DROP TRIGGER task_event_update")
            db.execute("DROP TABLE task_events")
        with self.assertRaisesRegex(CoordinatorConflict, "Event ledger"):
            LocalCoordinator(self.path)

class SchedulerTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim

    def plan(self, **kw):
        return self.store.plan_next(self.register(), **{
            "worker_id": "worker-a", "observed_head": "a"*40, "authorized": True, **kw})

    def test_priority_and_fifo_tiebreak_are_advisory_only(self):
        a = self.task_record()
        b = self.task_record(task_id="next", operation_key="next")
        self.assertEqual(self.plan()["task"]["taskKey"], a["taskKey"])
        choice = self.plan(priorities={b["taskKey"]: 100})
        self.assertEqual(choice["task"]["taskKey"], b["taskKey"])
        self.assertEqual(choice["task"]["state"], "READY")
        self.assertEqual(choice["task"]["attempts"], 0)

    def test_plan_excludes_stale_head_and_unverified_dependency(self):
        a = self.task_record(head="b"*40)
        b = self.task_record(task_id="next", operation_key="next", dependencies=[a["taskKey"]])
        plan = self.plan()
        self.assertEqual(plan["action"], "NO_ADMISSIBLE_TASK")
        self.assertEqual(plan["excluded"], {a["taskKey"]:"HEAD_CHANGED",
                                           b["taskKey"]:"DEPENDENCY_UNVERIFIED"})

    def test_plan_prioritizes_occupied_branch_over_new_claim(self):
        a = self.task_record()
        b = self.task_record(task_id="next", operation_key="next")
        self.claim(a["taskKey"])
        plan = self.plan(priorities={b["taskKey"]:100})
        self.assertEqual(plan["action"], "INSPECT_CLAIM")
        self.assertEqual(plan["task"]["taskKey"], a["taskKey"])

    def test_priority_map_rejects_unknown_scope_and_bool(self):
        a = self.task_record()
        for p in ({"f"*64:100}, {a["taskKey"]:True}, {a["taskKey"]:101}):
            with self.subTest(p=p), self.assertRaises(ValueError):
                self.plan(priorities=p)

    def test_budget_filters_new_claims_without_discarding_occupied_branch(self):
        a = self.task_record()
        b = self.task_record(task_id="next", operation_key="next")
        estimates = {a["taskKey"]: 90, b["taskKey"]: 20}
        plan = self.plan(remaining_seconds=50, reserve_seconds=10, estimates=estimates)
        self.assertEqual(plan["task"]["taskKey"], b["taskKey"])
        self.assertEqual(plan["excluded"][a["taskKey"]], "TIME_FIT")
        self.assertEqual(self.plan(remaining_starts=0)["excluded"][a["taskKey"]], "START_LIMIT")
        self.claim(a["taskKey"])
        self.assertEqual(self.plan(remaining_starts=0, remaining_seconds=0)["action"], "INSPECT_CLAIM")

    def test_missing_estimate_and_invalid_budget_fail_closed(self):
        a = self.task_record()
        self.assertEqual(self.plan(remaining_seconds=100)["excluded"][a["taskKey"]],
                         "ESTIMATE_MISSING")
        self.assertEqual(self.plan(remaining_seconds=10, reserve_seconds=10)["excluded"][a["taskKey"]],
                         "TIME_DRAIN")
        for kw in ({"remaining_seconds":True}, {"remaining_starts":-1},
                   {"reserve_seconds":-1}, {"estimates":{a["taskKey"]:0}}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.plan(**kw)

    def test_dashboard_scoped_counts_distinguish_reservation_and_completion(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        other = self.register(branch="other")
        self.store.register_task(other, worker_id="worker-a", task_id="other",
            operation_key="other", head="a"*40, authorized=True)
        result = self.store.dashboard(self.register(), worker_id="worker-a", authorized=True)
        self.assertEqual(result["states"]["CLAIMED"],1)
        self.assertEqual(result["registeredSessions"],1)
        self.assertEqual(result["reservedAttempts"],1)
        self.assertEqual(result["verifiedResults"],0)
        self.assertEqual(result["retainedEvents"],2)
        self.assertNotIn(a["taskKey"], str(result))
        self.assertEqual(result["scope"],"LOCAL_DATABASE_ONLY")
        with self.assertRaises(PermissionError):
            self.store.dashboard(self.register(), worker_id="worker-a", authorized=False)

class EventSemanticsTests(unittest.TestCase):
    def test_illegal_transition_or_attempt_change_not_a_valid_history(self):
        from autopilot.local_coordinator import _event_step_valid
        ready = dict(revision=0, state="READY", attempts=0, head="a"*40)
        claim = dict(revision=1, state="CLAIMED", attempts=1, head="a"*40,
                     kind="TRANSITION")
        self.assertTrue(_event_step_valid(ready, claim))
        for changes in (dict(attempts=0), dict(state="DONE"), dict(kind="REVISION"),
                        dict(head="b"*40), dict(revision=2)):
            with self.subTest(changes=changes):
                self.assertFalse(_event_step_valid(ready, {**claim, **changes}))
        self.assertTrue(_event_step_valid(claim, dict(claim, revision=2, kind="REVISION")))
        self.assertFalse(_event_step_valid(claim, dict(claim, revision=2, state="VERIFY",
                                                       kind="TRANSITION", attempts=2)))

class ReceiptIntegrityTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim
    verifier = ClaimLifecycleTests.verifier
    submit = ClaimLifecycleTests.submit
    verify = ClaimLifecycleTests.verify
    absence = ClaimLifecycleTests.absence

    def test_verification_receipt_cannot_certify_second_task(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.submit(a["taskKey"])
        self.verify(a["taskKey"])
        b = self.task_record(task_id="next", operation_key="next", head="b"*40)
        self.claim(b["taskKey"], observed_head="b"*40)
        self.submit(b["taskKey"], generation=2, result_head="c"*40)
        kw = dict(observed_commit="c"*40, observed_head="c"*40, ci_head="c"*40)
        with self.assertRaisesRegex(CoordinatorConflict, "consumed"):
            self.verify(b["taskKey"], **kw)
        self.assertEqual(self.verify(b["taskKey"], evidence_id="new-proof", **kw)["state"], "DONE")

    def test_recovery_receipt_cannot_be_replayed_in_another_attempt(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.absence(a["taskKey"], evidence_id="absence-one")
        self.claim(a["taskKey"], expected_revision=2)
        with self.assertRaisesRegex(CoordinatorConflict, "consumed"):
            self.absence(a["taskKey"], expected_revision=3, evidence_id="absence-one")
        self.assertEqual(self.absence(a["taskKey"], expected_revision=3,
                                     evidence_id="absence-two")["attempts"], 2)

    def test_same_commit_cannot_be_counted_as_second_completed_task(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.submit(a["taskKey"])
        self.verify(a["taskKey"])
        b = self.task_record(task_id="next", operation_key="next")
        self.claim(b["taskKey"])
        self.submit(b["taskKey"], generation=2)
        with self.assertRaisesRegex(CoordinatorConflict, "already credited"):
            self.verify(b["taskKey"], evidence_id="different-proof")

class StoreBoundaryTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register

    def test_directory_permissions_are_rechecked_for_existing_instance(self):
        self.register()
        self.path.parent.chmod(0o755)
        try:
            with self.assertRaisesRegex(ValueError, "directory"):
                self.register(session_id="other")
        finally:
            self.path.parent.chmod(0o700)

    def test_existing_instance_rejects_replaced_database_inode(self):
        self.register()
        moved = self.path.with_suffix(".old")
        self.path.rename(moved)
        self.path.touch(mode=0o600)
        with self.assertRaisesRegex(CoordinatorConflict, "identity changed"):
            self.register(session_id="other")
        self.path.unlink()
        moved.rename(self.path)
        self.assertEqual(self.register(), self.register())

    def test_foreign_database_is_not_initialized_as_coordinator(self):
        import sqlite3
        path = self.path.with_name("foreign.sqlite")
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE unrelated (id INTEGER)")
        path.chmod(0o600)
        with self.assertRaisesRegex(CoordinatorConflict, "another application"):
            LocalCoordinator(path)
        with sqlite3.connect(path) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(),
                             [("unrelated",)])

    def test_existing_database_requires_identity_marker(self):
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM coordinator_meta WHERE name='local-v1'")
        with self.assertRaisesRegex(CoordinatorConflict, "identity marker"):
            LocalCoordinator(self.path)

class LeaseIntegrityTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim
    verifier = ClaimLifecycleTests.verifier
    absence = ClaimLifecycleTests.absence

    def test_invalid_persisted_lease_cannot_be_used(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE task_leases SET heartbeat_ns=expires_ns")
        with self.assertRaisesRegex(CoordinatorConflict, "Invalid persisted lease"):
            self.store.inspect_claim(self.register(), a["taskKey"], worker_id="worker-a",
                                     expected_revision=1, authorized=True)

    def test_missing_branch_generation_cannot_restart_existing_fencing_history(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.absence(a["taskKey"])
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM branch_fences")
        with self.assertRaisesRegex(CoordinatorConflict, "history regressed"):
            self.claim(a["taskKey"], expected_revision=2)
        self.assertEqual(self.store.task(self.register(), a["taskKey"],
            worker_id="worker-a", authorized=True)["attempts"], 1)

    def test_missing_clock_watermark_cannot_be_reset_on_restart(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM coordinator_clock")
        with self.assertRaisesRegex(CoordinatorConflict, "watermark missing"):
            LocalCoordinator(self.path)

    def test_initialized_lease_table_cannot_be_recreated_on_restart(self):
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TABLE branch_fences")
        with self.assertRaisesRegex(CoordinatorConflict, "Lease schema"):
            LocalCoordinator(self.path)

class CompletionBoundaryTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim
    verifier = ClaimLifecycleTests.verifier
    submit = ClaimLifecycleTests.submit
    verify = ClaimLifecycleTests.verify

    def test_completion_cannot_release_branch_while_executor_is_unconfirmed(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.submit(a["taskKey"])
        with self.assertRaisesRegex(CoordinatorConflict, "confirmed stopped"):
            self.verify(a["taskKey"], executor_stopped=False)
        b = self.task_record(task_id="next", operation_key="next")
        with self.assertRaisesRegex(CoordinatorConflict, "Branch"):
            self.claim(b["taskKey"])
        self.assertEqual(self.verify(a["taskKey"])["state"], "DONE")

    def test_verifier_rejects_stored_owner_from_unrelated_scope(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.submit(a["taskKey"])
        other = self.register(branch="other", worker_id="other-worker")
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE tasks SET owner=? WHERE key=?", (other,a["taskKey"]))
        with self.assertRaisesRegex(CoordinatorConflict, "owner scope mismatch"):
            self.verify(a["taskKey"])

    def test_inconsistent_pending_result_cannot_overwrite_existing_evidence(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.submit(a["taskKey"])
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE task_results SET evidence=? WHERE task=?",
                       ("f"*64,a["taskKey"]))
        with self.assertRaisesRegex(CoordinatorConflict, "already contains"):
            self.verify(a["taskKey"])

class AdmissionWindowTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim
    verifier = ClaimLifecycleTests.verifier
    absence = ClaimLifecycleTests.absence

    def fake_clock(self):
        self.now = 1_000_000_000
        self.store = LocalCoordinator(self.path, clock_ns=lambda: self.now)

    def open(self, **kw):
        return self.store.open_admission(self.register(), **{
            "worker_id":"worker-a", "run_id":"run-a", "duration_seconds":60,
            "start_limit":3, "reserve_seconds":5, "authorized":True, **kw})

    def test_open_is_idempotent_and_cannot_reset_live_window(self):
        self.fake_clock()
        key = self.open()
        self.assertEqual(self.open(), key)
        with self.assertRaises(CoordinatorConflict):
            self.open(start_limit=4)
        with self.assertRaisesRegex(CoordinatorConflict, "still active"):
            self.open(run_id="run-b")
        self.now += 60*10**9
        self.assertNotEqual(self.open(run_id="run-b"), key)

    def test_admission_rejects_bad_limits_and_unresolved_branch(self):
        for kw in ({"duration_seconds":0}, {"start_limit":True}, {"reserve_seconds":60}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.open(**kw)
        a = self.task_record()
        self.claim(a["taskKey"])
        with self.assertRaisesRegex(CoordinatorConflict, "unresolved"):
            self.open()

    def test_admission_snapshot_is_scoped_and_survives_restart(self):
        self.fake_clock()
        key = self.open()
        self.now += 15*10**9
        self.store = LocalCoordinator(self.path, clock_ns=lambda: self.now)
        state = self.store.admission(self.register(), worker_id="worker-a", authorized=True)
        self.assertEqual((state["windowKey"],state["remainingSeconds"],
                          state["remainingStarts"],state["reserveSeconds"]),(key,45,3,5))
        other = self.register(branch="other")
        self.assertIsNone(self.store.admission(other, worker_id="worker-a", authorized=True))

    def test_admission_snapshot_denies_unauthorized_access(self):
        self.open()
        with self.assertRaises(PermissionError):
            self.store.admission(self.register(), worker_id="worker-a", authorized=False)

    def test_claim_charges_only_successful_reservation_and_cannot_bypass_window(self):
        self.fake_clock()
        key = self.open(start_limit=1)
        a = self.task_record()
        with self.assertRaises((ValueError, CoordinatorConflict)):
            self.claim(a["taskKey"])
        with self.assertRaisesRegex(CoordinatorConflict, "does not fit"):
            self.claim(a["taskKey"], window_key=key, estimated_seconds=56)
        self.claim(a["taskKey"], window_key=key, estimated_seconds=20)
        self.absence(a["taskKey"])
        with self.assertRaisesRegex(CoordinatorConflict, "start limit"):
            self.claim(a["taskKey"], expected_revision=2, window_key=key,
                       estimated_seconds=20)
        state = self.store.admission(self.register(), worker_id="worker-a", authorized=True)
        self.assertEqual(state["remainingStarts"],0)

    def test_expired_window_cannot_be_bypassed_by_another_session(self):
        self.fake_clock()
        key = self.open()
        a = self.task_record()
        self.now += 60*10**9
        other = self.register(session_id="other", worker_id="other")
        with self.assertRaisesRegex(CoordinatorConflict, "deadline"):
            self.store.claim(other, a["taskKey"], worker_id="other", expected_revision=0,
                observed_head="a"*40, authorized=True, window_key=key, estimated_seconds=1)
        with self.assertRaises((ValueError, CoordinatorConflict)):
            self.store.claim(other, a["taskKey"], worker_id="other", expected_revision=0,
                observed_head="a"*40, authorized=True)

    def test_admission_charge_ledger_is_transactional_and_detects_missing_charge(self):
        self.fake_clock()
        key = self.open()
        a = self.task_record()
        self.claim(a["taskKey"], window_key=key, estimated_seconds=20)
        self.absence(a["taskKey"])
        import sqlite3
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT attempt,estimate_seconds FROM admission_charges").fetchall(),
                             [(1,20)])
            db.execute("DELETE FROM admission_charges")
        with self.assertRaisesRegex(CoordinatorConflict, "ledger mismatch"):
            self.store.admission(self.register(), worker_id="worker-a", authorized=True)
        with self.assertRaisesRegex(CoordinatorConflict, "ledger mismatch"):
            self.claim(a["taskKey"], expected_revision=2, window_key=key, estimated_seconds=20)

    def test_managed_lease_and_heartbeat_cannot_extend_past_admission_reserve(self):
        self.fake_clock()
        key = self.open()
        a = self.task_record()
        claim = self.claim(a["taskKey"], window_key=key, estimated_seconds=20)
        cap = self.now+55*10**9
        self.assertEqual(claim["lease"]["expiresNs"], cap)
        self.now += 5*10**9
        renewed = self.store.heartbeat(self.register(),a["taskKey"],worker_id="worker-a",
            expected_revision=1,generation=1,lease_seconds=3600,authorized=True)
        self.assertEqual(renewed["lease"]["expiresNs"],cap)

    def test_planner_cannot_overstate_durable_budget_or_omit_claim_estimate(self):
        self.fake_clock()
        key = self.open(start_limit=1)
        a = self.task_record()
        def plan(**kw):
            return self.store.plan_next(self.register(), **{
                "worker_id":"worker-a","observed_head":"a"*40,"authorized":True, **kw})
        self.assertEqual(plan()["excluded"][a["taskKey"]],"ESTIMATE_MISSING")
        self.assertEqual(plan(remaining_seconds=900, estimates={a["taskKey"]:56})["excluded"][a["taskKey"]],"TIME_FIT")
        choice = plan(estimates={a["taskKey"]:20})
        self.assertEqual(choice["admission"],{"windowKey":key,"estimatedSeconds":20})
        self.claim(a["taskKey"],window_key=key,estimated_seconds=20)
        self.absence(a["taskKey"])
        self.assertEqual(plan(remaining_starts=99,estimates={a["taskKey"]:20})["excluded"][a["taskKey"]],"START_LIMIT")

class PriorityAgingTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim
    verifier = ClaimLifecycleTests.verifier
    absence = ClaimLifecycleTests.absence

    def test_older_ready_task_ages_by_scoped_observed_claims(self):
        a = self.task_record()
        b = self.task_record(task_id="next",operation_key="next")
        self.claim(b["taskKey"])
        self.absence(b["taskKey"])
        args = dict(worker_id="worker-a",observed_head="a"*40,authorized=True,
                    priorities={a["taskKey"]:99,b["taskKey"]:100})
        self.assertEqual(self.store.plan_next(self.register(),**args)["task"]["taskKey"],b["taskKey"])
        self.assertEqual(self.store.plan_next(self.register(),aging_every_starts=1,**args)["task"]["taskKey"],a["taskKey"])
        with self.assertRaises(ValueError):
            self.store.plan_next(self.register(),aging_every_starts=True,**args)

class DependencyEvidenceTests(unittest.TestCase):
    setUp = SessionRegistryTests.setUp
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim
    verifier = ClaimLifecycleTests.verifier
    submit = ClaimLifecycleTests.submit
    verify = ClaimLifecycleTests.verify

    def test_done_label_without_retained_evidence_does_not_unlock_dependency(self):
        a = self.task_record()
        self.claim(a["taskKey"])
        self.submit(a["taskKey"])
        self.verify(a["taskKey"])
        b = self.task_record(task_id="next",operation_key="next",head="b"*40,
                             dependencies=[a["taskKey"]])
        import sqlite3
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE task_results SET evidence=NULL WHERE task=?", (a["taskKey"],))
        plan = self.store.plan_next(self.register(),worker_id="worker-a",
                                    observed_head="b"*40,authorized=True)
        self.assertEqual(plan["excluded"][b["taskKey"]],"DEPENDENCY_UNVERIFIED")
        with self.assertRaisesRegex(CoordinatorConflict, "Dependency"):
            self.claim(b["taskKey"],observed_head="b"*40)

    def test_dashboard_reports_only_scoped_budget_and_not_provider_quota(self):
        key = self.store.open_admission(self.register(),worker_id="worker-a",run_id="run",
            duration_seconds=60,start_limit=2,reserve_seconds=5,authorized=True)
        a = self.task_record()
        self.claim(a["taskKey"],window_key=key,estimated_seconds=10)
        state = self.store.dashboard(self.register(),worker_id="worker-a",authorized=True)
        self.assertEqual(state["admission"]["remainingStarts"],1)
        self.assertEqual(state["admission"]["chargedStarts"],1)
        self.assertNotIn(key,str(state))
        other = self.register(branch="other")
        self.assertIsNone(self.store.dashboard(other,worker_id="worker-a",authorized=True)["admission"])

class CheckpointGateTests(unittest.TestCase):
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim
    verifier = ClaimLifecycleTests.verifier
    absence = ClaimLifecycleTests.absence
    submit = ClaimLifecycleTests.submit
    verify = ClaimLifecycleTests.verify
    replan = ConflictPlanningTests.replan

    def setUp(self):
        SessionRegistryTests.setUp(self)
        self.key = self.task_record()["taskKey"]
        self.auth = dict(worker_id="worker-a", authorized=True)

    def change(self, statement):
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(statement)

    def audit(self):
        return self.store.audit_event_history(self.register(), self.key, **self.auth)

    def test_invalid_head_in_retained_history(self):
        self.change("UPDATE task_events SET head='short'")
        self.assertIn("INVALID_EVENT_IDENTITY", self.audit()["reasons"])

    def test_negative_baseline_revision(self):
        self.change("UPDATE task_events SET kind='BASELINE', revision=-1")
        self.assertIn("INVALID_EVENT_IDENTITY", self.audit()["reasons"])

    def test_nonnumeric_attempts_do_not_crash_audit(self):
        self.claim(self.key)
        self.change("UPDATE task_events SET attempts='bad' WHERE revision=1")
        self.assertIn("INVALID_ATTEMPT_HISTORY", self.audit()["reasons"])

    def test_exhausted_ready_baseline(self):
        self.change("UPDATE task_events SET kind='BASELINE', attempts=3, revision=6")
        self.assertIn("INVALID_ATTEMPT_HISTORY", self.audit()["reasons"])

    def test_missing_origin_after_restart_redirects_plan(self):
        self.change("DELETE FROM task_events")
        self.store = LocalCoordinator(self.path)
        plan = self.store.plan_next(self.register(), observed_head="a"*40, **self.auth)
        self.assertEqual(plan["action"], "RECONCILE")
        self.assertEqual(plan["excluded"][self.key], "INCONSISTENT_CHECKPOINT")

    def test_lost_claim_event_rolls_back_charge_and_lease(self):
        window = self.store.open_admission(self.register(), run_id="run-a",
            duration_seconds=60, start_limit=1, **self.auth)
        self.change("DROP TRIGGER task_event_update")
        with self.assertRaisesRegex(CoordinatorConflict, "checkpoint"):
            self.claim(self.key, window_key=window, estimated_seconds=10)
        self.assertEqual(self.store.admission(self.register(), **self.auth)["remainingStarts"], 1)
        self.store = LocalCoordinator(self.path)
        result = self.claim(self.key, window_key=window, estimated_seconds=10)
        self.assertEqual(result["lease"]["generation"], 1)

    def test_lost_replan_event_rolls_back_receipt(self):
        self.change("DROP TRIGGER task_event_update")
        with self.assertRaisesRegex(CoordinatorConflict, "checkpoint"):
            self.replan(self.key)
        self.store = LocalCoordinator(self.path)
        self.assertEqual(self.replan(self.key)["revision"], 1)

    def test_lost_recovery_event_preserves_retry_history(self):
        self.claim(self.key)
        self.change("DROP TRIGGER task_event_update")
        with self.assertRaisesRegex(CoordinatorConflict, "checkpoint"):
            self.absence(self.key)
        self.store = LocalCoordinator(self.path)
        self.assertEqual(self.absence(self.key)["attempts"], 1)

    def test_lost_done_event_preserves_verification(self):
        self.claim(self.key)
        self.submit(self.key)
        self.change("DROP TRIGGER task_event_update")
        with self.assertRaisesRegex(CoordinatorConflict, "checkpoint"):
            self.verify(self.key)
        self.store = LocalCoordinator(self.path)
        self.assertEqual(self.verify(self.key)["state"], "DONE")

    def test_interrupted_dependency_does_not_unlock_next_claim(self):
        self.claim(self.key)
        self.submit(self.key)
        self.verify(self.key)
        self.change("DELETE FROM task_events WHERE revision=1")
        child = self.task_record(task_id="next", operation_key="next",
                                 head="b"*40, dependencies=[self.key])
        with self.assertRaisesRegex(CoordinatorConflict, "Dependency"):
            self.claim(child["taskKey"], observed_head="b"*40)


class LiveLeaseBudgetTests(unittest.TestCase):
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim
    verifier = ClaimLifecycleTests.verifier
    submit = ClaimLifecycleTests.submit
    heartbeat = LeaseTests.heartbeat
    inspect = LeaseTests.inspect
    change = CheckpointGateTests.change

    def setUp(self):
        SessionRegistryTests.setUp(self)
        AdmissionWindowTests.fake_clock(self)
        window = AdmissionWindowTests.open(self)
        self.key = self.task_record()["taskKey"]
        self.claim(self.key, lease_seconds=10, window_key=window, estimated_seconds=5)

    def test_missing_clock_while_open(self):
        self.change("DELETE FROM coordinator_clock")
        with self.assertRaisesRegex(CoordinatorConflict, "watermark missing"):
            self.inspect(self.key)

    def test_bad_persisted_generation_is_a_conflict(self):
        self.change("UPDATE task_leases SET generation=0")
        with self.assertRaisesRegex(CoordinatorConflict, "lease generation"):
            self.inspect(self.key)

    def test_renewal_cannot_rewind_heartbeat(self):
        self.change("UPDATE task_leases SET heartbeat_ns=heartbeat_ns+1")
        with self.assertRaisesRegex(CoordinatorConflict, "future"):
            self.heartbeat(self.key)

    def test_orphan_charge_does_not_make_lease_unmanaged(self):
        self.change("DELETE FROM admission_windows")
        with self.assertRaisesRegex(CoordinatorConflict, "admission window"):
            self.heartbeat(self.key)

    def test_missing_charge_cannot_lift_cap(self):
        self.change("DELETE FROM admission_charges")
        with self.assertRaisesRegex(CoordinatorConflict, "lease charge"):
            self.heartbeat(self.key, lease_seconds=3600)

    def test_late_charge_cannot_authorize_submission(self):
        self.now += 1
        self.change("UPDATE admission_charges SET charged_ns=charged_ns+1")
        with self.assertRaisesRegex(CoordinatorConflict, "before admission"):
            self.submit(self.key)

    def test_fence_rejects_extended_expiry(self):
        self.change("UPDATE task_leases SET expires_ns=issued_ns+56000000000")
        with self.assertRaisesRegex(CoordinatorConflict, "admission deadline"):
            self.store.check_fence(self.register(), self.key, worker_id="worker-a",
                expected_revision=1, generation=1, observed_head="a"*40, authorized=True)

    def test_unrecorded_renewal_rolls_back_expiry(self):
        self.change("DROP TRIGGER task_event_update")
        with self.assertRaisesRegex(CoordinatorConflict, "checkpoint"):
            self.heartbeat(self.key, lease_seconds=45)
        self.assertEqual(self.inspect(self.key)["lease"]["expiresNs"], self.now+10**10)

    def test_lost_submission_event_allows_retry_after_restart(self):
        self.change("DROP TRIGGER task_event_update")
        with self.assertRaisesRegex(CoordinatorConflict, "checkpoint"):
            self.submit(self.key)
        self.store = LocalCoordinator(self.path, clock_ns=lambda: self.now)
        self.assertEqual(self.submit(self.key)["state"], "VERIFY")

    def test_budget_damage_blocks_live_inspection_but_not_expiry(self):
        self.change("UPDATE admission_windows SET starts=0")
        with self.assertRaisesRegex(CoordinatorConflict, "ledger mismatch"):
            self.inspect(self.key)
        self.now += 10**10
        self.assertEqual(self.inspect(self.key)["state"], "QUARANTINED")


class ScopedThroughputTests(unittest.TestCase):
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim
    verifier = ClaimLifecycleTests.verifier
    absence = ClaimLifecycleTests.absence
    submit = ClaimLifecycleTests.submit
    verify = ClaimLifecycleTests.verify

    def setUp(self):
        SessionRegistryTests.setUp(self)
        self.key = self.task_record()["taskKey"]
        self.session = self.register()
        self.auth = dict(worker_id="worker-a", authorized=True)

    def plan(self, **kw):
        return self.store.plan_next(self.session, observed_head="a"*40, **self.auth, **kw)

    def test_snapshot_does_not_observe_uncommitted_state(self):
        with self.store._transaction() as db:
            db.execute("UPDATE tasks SET revision=1 WHERE key=?", (self.key,))
            self.assertEqual(self.store.task(self.session, self.key, **self.auth)["revision"], 0)
            self.assertEqual(len(self.store.events(self.session, **self.auth)["events"]), 1)

    def test_diagnostics_allow_concurrent_reserved_writer(self):
        with self.store._transaction():
            self.assertTrue(self.store.audit_event_history(self.session, self.key, **self.auth)["consistent"])
            self.assertEqual(self.store.wait_graph(self.session, **self.auth)["edges"], {self.key: []})
            self.assertEqual(self.store.replan_history(self.session, self.key, **self.auth), [])
            self.assertEqual(self.store.session(self.session, **self.auth)["branch"], "dev")

    def test_snapshot_is_read_only(self):
        import sqlite3
        with self.store._transaction(read_only=True) as db:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM task_events")

    def test_migration_restores_scope_indexes_without_replacing_history(self):
        indexes = {"task_scope", "session_scope", "charge_window", "event_task_seq"}
        with self.store._transaction() as db:
            for index in indexes:
                db.execute("DROP INDEX " + index)
        reopened = LocalCoordinator(self.path)
        with reopened._transaction(read_only=True) as db:
            self.assertTrue(indexes <= {r[0] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='index'")})
        self.assertTrue(reopened.audit_event_history(self.session, self.key, **self.auth)["historyComplete"])

    def test_busy_branch_does_not_load_fifo(self):
        from unittest.mock import patch
        from contextlib import contextmanager
        self.claim(self.key)
        statements = []
        transaction = self.store._transaction

        @contextmanager
        def observed(**kwargs):
            with transaction(**kwargs) as db:
                db.set_trace_callback(statements.append)
                yield db

        with patch.object(self.store, "_transaction", observed):
            self.assertEqual(self.plan()["action"], "INSPECT_CLAIM")
        self.assertFalse(any("ORDER BY rowid" in sql for sql in statements))

    def test_busy_branch_rejects_foreign_policy(self):
        self.claim(self.key)
        for option in ("priorities", "estimates"):
            with self.subTest(option=option), self.assertRaises(ValueError):
                self.plan(**{option: {"b"*64: 1}})

    def test_busy_branch_accepts_known_estimates(self):
        self.claim(self.key)
        self.assertEqual(self.plan(estimates={self.key: 10})["action"], "INSPECT_CLAIM")

    def test_index_preserves_registration_order(self):
        for i in range(12):
            self.task_record(task_id=f"extra-{i}", operation_key=f"extra-{i}")
        self.assertEqual(self.plan()["task"]["taskKey"], self.key)

    def test_graph_ignores_unreferenced_results(self):
        from unittest.mock import patch
        self.claim(self.key)
        self.submit(self.key)
        self.verify(self.key)
        self.task_record(task_id="next", operation_key="next")
        with patch.object(self.store, "_verified_keys", wraps=self.store._verified_keys) as check:
            self.store.wait_graph(self.session, **self.auth)
            check.assert_not_called()

    def test_scoped_attempt_totals_after_retry(self):
        self.claim(self.key)
        self.absence(self.key)
        self.claim(self.key, expected_revision=2)
        self.task_record(task_id="next", operation_key="next")
        data = self.store.dashboard(self.session, **self.auth)
        self.assertEqual((data["reservedAttempts"], data["states"]["READY"]), (2, 1))


class BatchReceiptTests(unittest.TestCase):
    change = CheckpointGateTests.change

    @staticmethod
    def populate(store, n):
        auth = dict(worker_id="worker-a", authorized=True)
        check = dict(worker_id="worker-b", authorized=True)
        scope = dict(repository="owner/repo", branch="dev")
        session = store.register_session(session_id="first", **scope, **auth)
        verifier = store.register_session(session_id="second", **scope, **check)
        keys = []
        for i in range(1, n+1):
            head = f"{i:040x}"
            result = f"{i+1:040x}"
            key = store.register_task(session, task_id=f"task-{i}", operation_key=f"op-{i}",
                                      head=head, **auth)["taskKey"]
            store.claim(session, key, observed_head=head, expected_revision=0, **auth)
            store.submit_result(session, key, generation=i, expected_revision=1, result_head=result, **auth)
            store.verify_result(verifier, key, expected_revision=2, observed_commit=result,
                observed_head=result, content_match=True, diff_in_scope=True, ci_head=result,
                ci_status="success", executor_stopped=True, evidence_id=f"proof-{i}",
                authenticated=True, **check)
            keys.append(key)
        return session, keys, auth

    def setUp(self):
        SessionRegistryTests.setUp(self)
        self.session, self.keys, self.auth = self.populate(self.store, 2)

    def plan(self):
        return self.store.plan_next(self.session, observed_head="a"*40, **self.auth)

    def child(self):
        return self.store.register_task(self.session, task_id="child", operation_key="child",
            dependencies=self.keys, head="a"*40, **self.auth)["taskKey"]

    def test_batch_boundary_and_query_count(self):
        from unittest.mock import patch
        from contextlib import contextmanager
        self.path = self.path.with_name("many.sqlite")
        self.store = LocalCoordinator(self.path)
        self.session, self.keys, self.auth = self.populate(self.store, 130)
        statements = []
        transaction = self.store._transaction

        @contextmanager
        def observed(**kwargs):
            with transaction(**kwargs) as db:
                db.set_trace_callback(statements.append)
                yield db

        with patch.object(self.store, "_transaction", observed):
            self.assertEqual(self.plan()["action"], "COMPLETE")
        self.assertEqual(sum("JOIN task_results" in sql for sql in statements), 2)
        self.assertEqual(sum("FROM task_events WHERE" in sql for sql in statements), 2)
        self.change("DELETE FROM task_events WHERE task=(SELECT key FROM tasks ORDER BY rowid DESC LIMIT 1)")
        self.assertEqual(self.plan()["action"], "NO_ADMISSIBLE_TASK")

    def test_dashboard_omits_only_missing_receipt(self):
        self.change("DELETE FROM task_results WHERE task=(SELECT key FROM tasks ORDER BY rowid LIMIT 1)")
        self.assertEqual(self.store.dashboard(self.session, **self.auth)["verifiedResults"], 1)

    def test_graph_omits_only_verified_edges(self):
        child = self.child()
        self.change("UPDATE task_results SET evidence='short' WHERE result_head=printf('%040x',2)")
        graph = self.store.wait_graph(self.session, **self.auth)
        self.assertEqual(graph["edges"][child], [self.keys[0]])

    def test_claim_rechecks_after_plan(self):
        child = self.child()
        self.assertEqual(self.plan()["action"], "CLAIM_CANDIDATE")
        self.change("UPDATE task_results SET verifier=(SELECT owner FROM tasks LIMIT 1)")
        with self.assertRaisesRegex(CoordinatorConflict, "Dependency"):
            self.store.claim(self.session, child, expected_revision=0, observed_head="a"*40, **self.auth)

    def test_valid_dependency_fan_in(self):
        child = self.child()
        self.assertEqual(self.store.claim(self.session, child, expected_revision=0,
            observed_head="a"*40, **self.auth)["state"], "CLAIMED")

    def test_corrupt_worker_hash_blocks_completion(self):
        self.change("UPDATE sessions SET worker='bad' WHERE key=(SELECT verifier FROM task_results LIMIT 1)")
        self.assertEqual(self.plan()["action"], "NO_ADMISSIBLE_TASK")

    def test_wrong_reviewer_branch_blocks_dependency(self):
        child = self.child()
        self.change("UPDATE sessions SET branch='other' WHERE key=(SELECT verifier FROM task_results LIMIT 1)")
        self.assertEqual(self.plan()["excluded"][child], "DEPENDENCY_UNVERIFIED")

    def test_invalid_result_head_cannot_complete(self):
        self.change("UPDATE task_results SET result_head=upper(printf('%040x', 255))")
        self.assertEqual(self.plan()["action"], "NO_ADMISSIBLE_TASK")

    def test_unchanged_result_not_counted(self):
        self.change("UPDATE task_results SET result_head=(SELECT head FROM tasks WHERE key=task_results.task)")
        self.assertEqual(self.store.dashboard(self.session, **self.auth)["verifiedResults"], 0)

    def test_hex_validation_requires_full_ascii_identity(self):
        from autopilot.local_coordinator import _key, _sha
        for validator, size in ((_key, 64), (_sha, 40)):
            for suffix in ("\n", "Ａ", "F", " ", "０"):
                with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                    validator("a"*(size-1)+suffix)


class StoredDependencyTests(unittest.TestCase):
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record
    claim = TaskRegistryTests.claim

    def setUp(self):
        SessionRegistryTests.setUp(self)
        self.session = self.register()
        self.key = self.task_record()["taskKey"]
        self.auth = dict(worker_id="worker-a", authorized=True)

    def damage(self, raw):
        with self.store._transaction() as db:
            db.execute("UPDATE tasks SET dependencies=? WHERE key=?", (raw, self.key))

    def plan(self, **kw):
        return self.store.plan_next(self.session, observed_head="a"*40, **self.auth, **kw)

    def test_falsey_json_never_unlocks_claim(self):
        for raw in ("{}", "null", "false", "0", '""'):
            self.damage(raw)
            with self.subTest(raw=raw), self.assertRaises(CoordinatorConflict):
                self.claim(self.key)

    def test_malformed_row_does_not_starve_valid_work(self):
        other = self.task_record(task_id="next", operation_key="next")
        self.damage("[")
        plan = self.plan(priorities={self.key: 100})
        self.assertEqual(plan["task"]["taskKey"], other["taskKey"])
        self.assertEqual(plan["excluded"][self.key], "INVALID_DEPENDENCIES")

    def test_nested_or_invalid_keys_do_not_break_planner(self):
        for raw in ("[[]]", "[{}]", "[true]", '["bad"]', "["*2000 + "]"*2000):
            self.damage(raw)
            with self.subTest(raw=raw[:12]):
                self.assertEqual(self.plan()["action"], "NO_ADMISSIBLE_TASK")

    def test_blob_not_accepted_as_empty_list(self):
        self.damage(b"[]")
        with self.assertRaises(CoordinatorConflict):
            self.store.task(self.session, self.key, **self.auth)

    def test_duplicate_links_do_not_collapse_in_graph(self):
        import json
        other = self.task_record(task_id="next", operation_key="next")
        self.damage(json.dumps([other["taskKey"]]*2))
        with self.assertRaises(CoordinatorConflict):
            self.store.wait_graph(self.session, **self.auth)

    def test_self_loop_remains_diagnosable(self):
        import json
        self.damage(json.dumps([self.key]))
        self.assertEqual(self.plan()["excluded"][self.key], "INVALID_DEPENDENCIES")
        graph = self.store.wait_graph(self.session, **self.auth)
        self.assertEqual(graph["cycles"], [[self.key]])

    def test_missing_dependency_is_not_a_pending_predecessor(self):
        import json
        self.damage(json.dumps(["b"*64]))
        self.assertEqual(self.plan()["excluded"][self.key], "INVALID_DEPENDENCIES")
        with self.assertRaises(CoordinatorConflict):
            self.claim(self.key)

    def test_damaged_edges_do_not_roll_back_quarantine(self):
        self.claim(self.key)
        self.damage("null")
        result = self.store.quarantine(self.session, self.key, expected_revision=1, **self.auth)
        self.assertIsNone(result["dependencies"])
        self.assertEqual(self.plan()["action"], "RECONCILE")

    def test_registration_batches_scope_checks(self):
        from contextlib import contextmanager
        from unittest.mock import patch
        keys = [self.task_record(task_id=f"t-{n}", operation_key=f"op-{n}")["taskKey"]
                for n in range(129)]
        statements = []
        transaction = self.store._transaction

        @contextmanager
        def observed(**kwargs):
            with transaction(**kwargs) as db:
                db.set_trace_callback(statements.append)
                yield db

        with patch.object(self.store, "_transaction", observed):
            task = self.task_record(task_id="last", operation_key="last", dependencies=keys)
        self.assertEqual(task["dependencies"], sorted(keys))
        self.assertEqual(sum("AND key IN (" in query for query in statements), 2)
        with self.assertRaises(KeyError):
            self.task_record(task_id="missing", operation_key="missing", dependencies=keys+["f"*64])

    def test_busy_policy_uses_union_of_scope_keys(self):
        self.claim(self.key)
        self.assertEqual(self.plan(priorities={self.key: 10}, estimates={self.key: 1})["action"],
                         "INSPECT_CLAIM")
        with self.assertRaises(ValueError):
            self.plan(priorities={self.key: 10}, estimates={"f"*64: 1})


class EventBatchTests(unittest.TestCase):
    register = SessionRegistryTests.register
    task_record = TaskRegistryTests.task_record

    def setUp(self):
        SessionRegistryTests.setUp(self)
        self.session = self.register()
        self.auth = dict(worker_id="worker-a", authorized=True)
        for i in range(4):
            self.task_record(task_id=f"task-{i}", operation_key=f"op-{i}")

    def batch(self, **kw):
        return self.store.event_batch(self.session, **{**self.auth, "limit": 1, **kw})

    def test_resume_after_restart_excludes_new_appends(self):
        import json
        first = self.batch()
        cursor = json.loads(json.dumps(first["nextCursor"]))
        self.task_record()
        self.store = LocalCoordinator(self.path)
        rest = self.batch(cursor=cursor, limit=4)
        self.assertEqual(len(rest["events"]), 3)
        self.assertIsNone(rest["nextCursor"])
        self.assertEqual(len(self.batch(after=rest["nextAfter"])["events"]), 1)

    def test_foreign_sequence_gaps_are_valid(self):
        other = self.register(branch="other")
        self.store.register_task(other, task_id="other", operation_key="other", head="b"*40, **self.auth)
        self.task_record()
        first = self.batch(limit=4)
        self.assertEqual(self.batch(cursor=first["nextCursor"])["nextAfter"], first["nextAfter"]+2)

    def test_empty_batch_preserves_cursor(self):
        self.assertEqual(self.batch(after=99), dict(events=[], hasMore=False, nextAfter=99, nextCursor=None))

    def test_wrong_scope_rejected(self):
        cursor = self.batch()["nextCursor"]
        self.session = self.register(branch="other")
        with self.assertRaises(CoordinatorConflict):
            self.batch(cursor=cursor)

    def test_reauthorize_each_page(self):
        cursor = self.batch()["nextCursor"]
        with self.assertRaises(PermissionError):
            self.batch(cursor=cursor, authorized=False)

    def test_sequence_overflow_is_validation_error(self):
        for method in (self.store.events, self.store.event_batch):
            with self.assertRaises(ValueError):
                method(self.session, after=2**63, **self.auth)

    def test_invalid_cursor_types_and_ranges(self):
        cursor = self.batch()["nextCursor"]
        for changes in ({"after": True}, {"through": 0}, {"remaining": 99},
                        {"remaining": False}, {"extra": 0}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.batch(cursor={**cursor, **changes})

    def test_ambiguous_start_rejected(self):
        cursor = self.batch()["nextCursor"]
        with self.assertRaises(ValueError):
            self.batch(cursor=cursor, after=1)

    def test_missing_anchor(self):
        cursor = self.batch()["nextCursor"]
        with self.store._transaction() as db:
            db.execute("DELETE FROM task_events WHERE seq=?", (cursor["after"],))
        with self.assertRaisesRegex(CoordinatorConflict, "boundary"):
            self.batch(cursor=cursor)

    def test_loss_inside_window_detected_at_completion(self):
        cursor = self.batch()["nextCursor"]
        with self.store._transaction() as db:
            db.execute("DELETE FROM task_events WHERE seq=?", (cursor["after"]+1,))
        with self.assertRaisesRegex(CoordinatorConflict, "count"):
            self.batch(cursor=cursor, limit=10)
