"""Session isolation and contention tests against actual local filesystem locks."""
import multiprocessing as mp
import tempfile
import unittest
from pathlib import Path
from autopilot import checkpoint


def snapshot(revision=0, head="a"*40, **kw):
    return {"version":1,"repository":"o/r","branch":"main","head":head,
            "tasks":[],"checkpointRevision":revision,**kw}


def concurrent_save(path, head, start, results):
    start.wait(10)
    try:
        checkpoint.save_checkpoint_file(snapshot(1, head), path, expected_revision=0)
        results.put("saved")
    except (ValueError, RuntimeError) as exc:
        results.put(type(exc).__name__)


class ConcurrencyTests(unittest.TestCase):
    def coordinator(self):
        from autopilot import concurrency
        return concurrency

    def test_isolated_state_keys_and_case_normalized_repository(self):
        c = self.coordinator()
        a = c.session_state_key("O/R", "main", "session-a")
        self.assertEqual(a,c.session_state_key("o/r","main","session-a"))
        self.assertNotEqual(a,c.session_state_key("o/r","main","session-b"))
        self.assertNotEqual(a,c.session_state_key("o/r","Main","session-a"))
        self.assertNotEqual(a,c.session_state_key("o/other","main","session-a"))
        self.assertRegex(a,r"^[a-f0-9]{64}$")

    def test_session_identifier_not_exposed_in_storage_key(self):
        c = self.coordinator()
        self.assertNotIn("private-session", c.session_state_key("o/r","main","private-session"))
        for bad in ("", " ", None, "a\n"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                c.session_state_key("o/r","main",bad)

    def test_distinct_sessions_have_distinct_task_branches(self):
        c = self.coordinator()
        a = c.session_branch("o/r","main","session-a")
        self.assertRegex(a,r"^autopilot/session-[a-f0-9]{64}$")
        self.assertNotEqual(a,c.session_branch("o/r","main","session-b"))

    def test_checkpoint_session_identity_cannot_change(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"checkpoint.json"
            original=snapshot(sessionId="session-a")
            checkpoint.save_checkpoint_file(original,path)
            for other in (snapshot(1,sessionId="session-b"),snapshot(1)):
                with self.assertRaises(ValueError):
                    checkpoint.save_checkpoint_file(other,path,expected_revision=0)
                self.assertEqual(checkpoint.load_checkpoint_file(path),original)

    def test_checkpoint_lock_rejects_competing_writer(self):
        c=self.coordinator()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"checkpoint.json"
            checkpoint.save_checkpoint_file(snapshot(),path)
            with c.exclusive_file_lock(path):
                with self.assertRaises(c.ResourceBusy):
                    checkpoint.save_checkpoint_file(snapshot(1),path,expected_revision=0)
            checkpoint.save_checkpoint_file(snapshot(1),path,expected_revision=0)

    def test_different_checkpoints_can_be_written_independently(self):
        c=self.coordinator()
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"a.json",Path(d)/"b.json"
            with c.exclusive_file_lock(a):
                checkpoint.save_checkpoint_file(snapshot(sessionId="b"),b)
            self.assertEqual(checkpoint.load_checkpoint_file(b)["sessionId"],"b")

    def test_lock_released_after_exception(self):
        c=self.coordinator()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"checkpoint.json"
            with self.assertRaisesRegex(RuntimeError,"intentional"):
                with c.exclusive_file_lock(path):
                    raise RuntimeError("intentional")
            with c.exclusive_file_lock(path):
                pass

    def test_compare_and_swap_has_exactly_one_winner_across_processes(self):
        self.coordinator()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"checkpoint.json"
            checkpoint.save_checkpoint_file(snapshot(),path)
            ctx=mp.get_context("spawn")
            start, results=ctx.Event(),ctx.Queue()
            processes=[ctx.Process(target=concurrent_save,args=(path,h*40,start,results)) for h in ("b","c")]
            try:
                for p in processes: p.start()
                start.set()
                outcomes=[results.get(timeout=15) for _ in processes]
                self.assertEqual(outcomes.count("saved"),1)
                self.assertEqual(checkpoint.load_checkpoint_file(path)["checkpointRevision"],1)
            finally:
                for p in processes:
                    p.join(timeout=5)
                    if p.is_alive(): p.terminate(); p.join()
                results.close()
                results.join_thread()

    def test_remote_mutation_requires_fresh_head_and_atomic_guard(self):
        c=self.coordinator()
        args=dict(expected_head="a"*40,observed_head="a"*40,authorized=True,
                  atomic_guard=True,existing_effect=False)
        self.assertEqual(c.remote_write_decision(**args),"CAS_WRITE")
        self.assertEqual(c.remote_write_decision(**{**args,"observed_head":"b"*40}),"RECONCILE_HEAD")
        self.assertEqual(c.remote_write_decision(**{**args,"atomic_guard":False}),"ISOLATE_OR_BLOCK")
        self.assertEqual(c.remote_write_decision(**{**args,"existing_effect":True}),"VERIFY_EXISTING")
        self.assertEqual(c.remote_write_decision(**{**args,"existing_effect":None}),"RECONCILE_EFFECT")
        self.assertEqual(c.remote_write_decision(**{**args,"authorized":False}),"BLOCKED")
