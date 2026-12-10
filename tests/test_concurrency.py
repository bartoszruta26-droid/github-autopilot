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

    def test_session_namespace_requires_canonical_short_branch(self):
        c = self.coordinator()
        for branch in ("refs/heads/main", "refs/heads/feature/a", "refs/tags/v1"):
            with self.subTest(branch=branch):
                with self.assertRaises(ValueError):
                    c.session_state_key("o/r", branch, "session-a")
                with self.assertRaises(ValueError):
                    c.session_branch("o/r", branch, "session-a")
        self.assertRegex(c.session_state_key("o/r", "feature/a", "session-a"),
                         r"^[a-f0-9]{64}$")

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



def hold_lock_until_terminated(path, ready):
    from autopilot.concurrency import exclusive_file_lock
    import time
    with exclusive_file_lock(path):
        ready.set()
        time.sleep(60)


class LocalRecoveryTests(unittest.TestCase):
    def test_checkpoint_reader_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"target.json"
            alias=Path(d)/"alias.json"
            checkpoint.save_checkpoint_file(snapshot(),target)
            alias.symlink_to(target)
            with self.assertRaises((ValueError,OSError)):
                checkpoint.load_checkpoint_file(alias)

    def test_checkpoint_reader_rejects_nonfinite_exponent(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"state.json"
            path.write_text('{"tasks":[],"extra":1e9999}',encoding="utf-8")
            with self.assertRaises(ValueError):
                checkpoint.load_checkpoint_file(path)

    def test_lock_namespace_rejects_reserved_suffix(self):
        from autopilot.concurrency import exclusive_file_lock
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                with exclusive_file_lock(Path(d)/"state.json.lock"):
                    pass

    def test_invalid_repo_segments_rejected_in_session_key(self):
        from autopilot.concurrency import session_state_key
        for repo in ("./r","o/..","../r"):
            with self.subTest(repo=repo), self.assertRaises(ValueError):
                session_state_key(repo,"main","session-a")

    def test_process_termination_releases_lock(self):
        from autopilot.concurrency import exclusive_file_lock, ResourceBusy
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"state.json"
            checkpoint.save_checkpoint_file(snapshot(),path)
            ctx=mp.get_context("spawn")
            ready=ctx.Event()
            child=ctx.Process(target=hold_lock_until_terminated,args=(path,ready))
            child.start()
            try:
                self.assertTrue(ready.wait(15))
                with self.assertRaises(ResourceBusy):
                    with exclusive_file_lock(path):
                        pass
            finally:
                child.terminate()
                child.join(10)
                if child.is_alive():
                    child.kill()
                    child.join(5)
            self.assertFalse(child.is_alive())
            checkpoint.save_checkpoint_file(snapshot(1),path,expected_revision=0)
            self.assertEqual(checkpoint.load_checkpoint_file(path)["checkpointRevision"],1)

    def test_pending_commit_and_evidence_cannot_be_erased(self):
        from copy import deepcopy
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"state.json"
            task={"id":"one","state":"VERIFY","dependsOn":[],"acceptance":["check"],
                  "evidence":["remote write observed"],"commitSha":"b"*40}
            original=snapshot(tasks=[task])
            checkpoint.save_checkpoint_file(original,path)
            for updates in ({"state":"READY"},{"commitSha":"c"*40},{"evidence":[]}):
                candidate=deepcopy(original)
                candidate["checkpointRevision"]=1
                candidate["tasks"][0].update(updates)
                with self.subTest(updates=updates),self.assertRaises(ValueError):
                    checkpoint.save_checkpoint_file(candidate,path,expected_revision=0)
                self.assertEqual(checkpoint.load_checkpoint_file(path),original)
            candidate=deepcopy(original)
            candidate["checkpointRevision"]=1
            candidate["tasks"][0]["state"]="DONE"
            candidate["tasks"][0]["evidence"].append("tests passed")
            checkpoint.save_checkpoint_file(candidate,path,expected_revision=0)
            self.assertEqual(checkpoint.load_checkpoint_file(path),candidate)

    def test_lock_rejects_existing_nonprivate_file(self):
        from autopilot.concurrency import exclusive_file_lock
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"state.json"
            lock=Path(d)/"state.json.lock"
            lock.write_bytes(b"existing")
            lock.chmod(0o644)
            with self.assertRaises(ValueError):
                with exclusive_file_lock(target):
                    pass
            self.assertEqual(lock.read_bytes(),b"existing")

    def test_lock_rejects_hardlinked_file(self):
        from autopilot.concurrency import exclusive_file_lock
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"state.json"
            lock=Path(d)/"state.json.lock"
            original=Path(d)/"original"
            original.write_bytes(b"unchanged")
            original.chmod(0o600)
            lock.hardlink_to(original)
            with self.assertRaises(ValueError):
                with exclusive_file_lock(target):
                    pass
            self.assertEqual(original.read_bytes(),b"unchanged")

    def test_lock_reuses_private_inode_without_unlinking(self):
        from autopilot.concurrency import exclusive_file_lock
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"state.json"
            lock=Path(d)/"state.json.lock"
            with exclusive_file_lock(target):
                before=lock.stat()
                self.assertEqual(before.st_mode & 0o777,0o600)
            with exclusive_file_lock(target):
                self.assertEqual(lock.stat().st_ino,before.st_ino)

    def test_lock_rejects_replaced_sidecar_after_acquisition(self):
        from unittest.mock import patch
        from autopilot import concurrency as c
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "state.json"
            sidecar = Path(d) / "state.json.lock"
            real_flock = c.fcntl.flock
            def replaced(fd, flags):
                real_flock(fd, flags)
                sidecar.rename(Path(d) / "old.lock")
                sidecar.touch(mode=0o600)
            with patch.object(c.fcntl, "flock", side_effect=replaced):
                with self.assertRaisesRegex(ValueError, "pathname changed"):
                    with c.exclusive_file_lock(target):
                        self.fail("Replaced lock must not yield")
            with c.exclusive_file_lock(target):
                pass

    def test_lock_rejects_permission_change_after_acquisition(self):
        from unittest.mock import patch
        from autopilot import concurrency as c
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "state.json"
            sidecar = Path(d) / "state.json.lock"
            real_flock = c.fcntl.flock
            def changed(fd, flags):
                real_flock(fd, flags)
                sidecar.chmod(0o644)
            with patch.object(c.fcntl, "flock", side_effect=changed):
                with self.assertRaisesRegex(ValueError, "metadata changed"):
                    with c.exclusive_file_lock(target):
                        self.fail("Nonprivate lock must not yield")
            self.assertEqual(sidecar.stat().st_mode & 0o777, 0o644)
