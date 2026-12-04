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
