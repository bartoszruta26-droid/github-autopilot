"""AP-038 durable cursor, CAS and recovery; no remote transport."""
import json
from pathlib import Path
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from autopilot.application_ledger import ApplicationLedger, LedgerConflict
from autopilot import application_events as events
import test_application_event_integration as integration

class CursorTests(unittest.TestCase):
    def setUp(self):
        fixture=integration.EventIntegrationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.store=fixture.store
        self.path=fixture.path
        self.command=fixture.command
        self.auth=fixture.auth
        self.frame=fixture.frame
    def reserve(self):
        self.store.reserve(self.command,**self.auth)
    def start(self,**kw):
        return self.store.start_event_cursor(self.command,stream_id="stream-1",
                    protocol=events.PROTOCOL,**dict(self.auth,**kw))
    def advance(self,revision=0,raw=None,store=None):
        return (store or self.store).advance_event_cursor(self.command,
                    self.frame(kind="RUNNING") if raw is None else raw,
                    expected_revision=revision,**self.auth)
    def status(self,**kw):
        return self.store.event_cursor(self.command,**dict(self.auth,**kw))
    def test_requires_existing_exact_reserved_handoff(self):
        self.assertEqual(self.start()["action"],"RECONCILE")
        self.reserve()
        self.assertEqual(self.start()["revision"],0)
        self.assertEqual(self.status()["state"]["sequence"],0)
    def test_restart_and_stale_revision(self):
        self.reserve();self.start()
        self.assertEqual(self.advance()["revision"],1)
        self.store=ApplicationLedger(self.path)
        self.assertEqual(self.status()["state"]["sequence"],1)
        self.assertEqual(self.start()["action"],"RECONCILE")
        with self.assertRaises(LedgerConflict):self.advance()
        self.assertEqual(self.status()["revision"],1)
    def test_duplicate_does_not_increment_revision_when_clock_unchanged(self):
        self.reserve();self.start();self.advance()
        result=self.advance(1)
        self.assertEqual(result["action"],"DUPLICATE")
        self.assertEqual(result["revision"],1)
    def test_bad_frame_persists_poll_and_does_not_advance(self):
        self.reserve();self.start()
        result=self.advance(raw=b'{"bad":1}')
        self.assertEqual(result["action"],"POLL_RECONCILE")
        self.assertEqual(result["state"]["sequence"],0)
        self.assertEqual(result["state"]["state"],"POLL")
        self.assertEqual(self.advance(1)["action"],"POLL_RECONCILE")
        self.assertEqual(self.store.reserve(self.command,**self.auth)["status"],"RECONCILE")
    def test_authorization_and_revision_validation(self):
        self.reserve();self.start()
        self.assertEqual(self.status(authorized=False)["action"],"BLOCKED")
        self.assertEqual(self.store.advance_event_cursor(self.command,self.frame(),
            expected_revision=0,**dict(self.auth,authenticated=False))["action"],"BLOCKED")
        self.assertEqual(self.status()["revision"],0)
        for invalid in (True,-1,None):
            with self.assertRaises(ValueError):self.advance(invalid)
    def test_concurrent_cas_only_one_advances(self):
        self.reserve();self.start()
        barrier=Barrier(6)
        def run(_):
            local=ApplicationLedger(self.path)
            barrier.wait(timeout=10)
            try:return self.advance(store=local)["action"]
            except LedgerConflict:return "CONFLICT"
        with ThreadPoolExecutor(max_workers=6) as pool:
            outcomes=list(pool.map(run,range(6)))
        self.assertEqual(outcomes.count("OBSERVED"),1)
        self.assertEqual(outcomes.count("CONFLICT"),5)
    def test_terminal_hint_retains_reservation(self):
        self.reserve();self.start()
        r=self.advance(raw=self.frame())
        self.assertEqual(r["action"],"POLL_VERIFY")
        self.assertEqual(self.store.status(self.command,**self.auth)["localState"],"RESERVED")
        self.assertFalse(r["dispatchAuthorized"])
    def test_v1_migration_preserves_existing_reservation(self):
        import sqlite3
        self.reserve()
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TABLE event_cursors")
            db.execute("DROP TABLE ledger_meta")
            db.execute("CREATE TABLE ledger_meta (version INTEGER PRIMARY KEY CHECK(version=1))")
            db.execute("INSERT INTO ledger_meta VALUES (1)")
        self.store=ApplicationLedger(self.path)
        self.assertEqual(self.store.reserve(self.command,**self.auth)["status"],"RECONCILE")
        self.assertEqual(self.start()["revision"],0)

    def test_v2_migration_retains_cursor_without_resume_eligibility(self):
        import sqlite3
        self.reserve();self.start();self.advance()
        with sqlite3.connect(self.path) as db:
            db.execute("ALTER TABLE event_cursors RENAME TO old_cursors")
            db.execute("CREATE TABLE event_cursors (key TEXT PRIMARY KEY REFERENCES operations(key), revision INTEGER NOT NULL CHECK(revision>=0), state TEXT NOT NULL)")
            db.execute("INSERT INTO event_cursors SELECT key,revision,state FROM old_cursors")
            db.execute("DROP TABLE old_cursors")
            db.execute("DROP TABLE ledger_meta")
            db.execute("CREATE TABLE ledger_meta (version INTEGER PRIMARY KEY CHECK(version=2))")
            db.execute("INSERT INTO ledger_meta VALUES (2)")
        self.store=ApplicationLedger(self.path)
        result=self.status()
        self.assertEqual(result["revision"],1)
        self.assertEqual(result["state"]["sequence"],1)
        self.assertFalse(result["resumeEligible"])
        self.assertEqual(result["resumeCount"],0)
        self.assertEqual(self.store.reserve(self.command,**self.auth)["status"],"RECONCILE")
