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

    def test_atomic_claim_one_winner_with_3_6_12_local_workers(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        for n in (3, 6, 12):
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
