"""Published-CI command and durable restart contract, no real credentials."""
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from autopilot.ci_verify_cli import verify_published,parse_requirements
from autopilot.github_ci_reader import GitHubCIReader

HEAD="a"*40
TREE="b"*40


class PublishedTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,5,tzinfo=dt.timezone.utc)
        self.reader=GitHubCIReader(repo="owner/project",ref="refs/heads/ci",
            event="push",requirements={11:["unit"]},get_json=lambda *args:None)
        self.reader.read_ref=lambda *args:(HEAD,TREE)
        self.reader.observe=lambda *args:{}

    def clock(self):
        return self.now.isoformat()

    def verify(self,folder,**kw):
        return verify_published(self.reader,head=HEAD,tree=TREE,state_dir=folder,
                                clock=self.clock,**kw)

    def test_explicit_resume_preserves_scope_deadline_and_retry_count(self):
        with tempfile.TemporaryDirectory() as d:
            first=self.verify(d,sleep=None)
            self.assertEqual(first["reason"],"TIMER_UNAVAILABLE")
            with self.assertRaises(ValueError):
                self.verify(d,sleep=None)
            with self.assertRaises(ValueError):
                self.verify(d,resume=True,minutes=33,sleep=None)
            self.now+=dt.timedelta(seconds=15)
            second=self.verify(d,resume=True,sleep=None)
            self.assertEqual(second["checks"],2)
            self.assertEqual(first["budget"]["deadlineAt"],second["budget"]["deadlineAt"])
            self.reader.event="pull_request"
            with self.assertRaises(ValueError):
                self.verify(d,resume=True,sleep=None)

    def test_terminal_checkpoint_not_silently_replayed(self):
        self.reader.read_ref=lambda *args:("c"*40,TREE)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.verify(d,sleep=None)["state"],"STALE")
            with self.assertRaises(ValueError):
                self.verify(d,resume=True,sleep=None)

    def test_checkpoint_permissions_and_symlinks(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"ci-checkpoint.json"
            target=Path(d)/"target"
            target.write_text("{}")
            p.symlink_to(target)
            with self.assertRaises(OSError):
                self.verify(d,sleep=None)
            self.assertEqual(target.read_text(),"{}")
            p.unlink()
            p.write_text("{}")
            p.chmod(0o644)
            with self.assertRaises(ValueError):
                self.verify(d,sleep=None)
            p.chmod(0o600)
            p.write_text('{"scope":{},"scope":{}}')
            with self.assertRaises(ValueError):
                self.verify(d,sleep=None)

    def test_workflow_arguments(self):
        self.assertEqual(parse_requirements(["11:unit","11:bwe-cpu","12:matrix (aarch64)"]),
                         {11:["unit","bwe-cpu"],12:["matrix (aarch64)"]})
        for items in (["0:unit"],["11:"],["11:unit","11:unit"],["x:unit"]):
            with self.assertRaises(ValueError):
                parse_requirements(items)

    def test_initial_cli_time_is_emitted_and_reused_only_for_fresh_budget(self):
        import io
        from autopilot.ci_verify_cli import main
        initial=self.clock()
        stream=io.StringIO()
        argv=["ci_verify_cli","--repo","owner/project","--ref","refs/heads/ci",
              "--head",HEAD,"--tree",TREE,"--event","push","--gh","/fixture/gh",
              "--state-dir","/fixture/state","--require","11:unit"]
        def transport(**kw):
            self.assertIn("[2026-12-05T01:00:00+01:00] [VERBOSE 4] [PLAN]",
                          stream.getvalue())
            return object()
        with patch("autopilot.ci_verify_cli.stamp",return_value=initial), \
                patch("autopilot.ci_verify_cli.GHGet",side_effect=transport), \
                patch("autopilot.ci_verify_cli.GitHubCIReader",return_value=self.reader), \
                patch("autopilot.ci_verify_cli.verify_published",
                      return_value={"state":"PENDING_CI"}) as verify, \
                patch("sys.stderr",stream),patch("sys.stdout",io.StringIO()):
            with patch("sys.argv",argv):
                self.assertEqual(main(),2)
            self.assertEqual(verify.call_args.kwargs.get("started_at"),initial)
            stream.seek(0)
            stream.truncate()
            with patch("sys.argv",argv+["--resume"]):
                self.assertEqual(main(),2)
            self.assertIsNone(verify.call_args.kwargs.get("started_at"))

    def test_explicit_initial_observation_counts_setup_time_without_deadline_reset(self):
        initial=self.clock()
        self.now+=dt.timedelta(minutes=3)
        with tempfile.TemporaryDirectory() as d:
            first=self.verify(d,sleep=None,minutes=10,started_at=initial)
            self.assertEqual(first["budget"]["startedAt"],initial)
            self.assertEqual(first["budget"]["deadlineAt"],
                (dt.datetime.fromisoformat(initial)+dt.timedelta(minutes=10)).isoformat())
            self.assertEqual(first["budget"]["lastObservedAt"],self.clock())
            with self.assertRaises(ValueError):
                self.verify(d,resume=True,sleep=None,started_at=self.clock())


    def test_ci_state_permission_loss_blocks_further_provider_reads(self):
        from autopilot.ci_wait import CheckpointWriteError
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            checkpoint=folder/"ci-checkpoint.json"
            def read_ref(*args):
                folder.chmod(0o755)
                return HEAD,TREE
            self.reader.read_ref=read_ref
            with patch.object(self.reader,"observe",return_value={}) as observe:
                try:
                    with self.assertRaises((ValueError,CheckpointWriteError)):
                        self.verify(d,sleep=None)
                    observe.assert_not_called()
                    saved=json.loads(checkpoint.read_text())
                    self.assertEqual(saved["wait"]["reason"],"OBSERVATION_PENDING")
                finally:
                    folder.chmod(0o700)

    def test_ci_state_permission_loss_cannot_write_later_observation(self):
        from autopilot.ci_wait import CheckpointWriteError
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            checkpoint=folder/"ci-checkpoint.json"
            def observe(*args):
                folder.chmod(0o755)
                return {}
            self.reader.observe=observe
            try:
                with self.assertRaises((ValueError,CheckpointWriteError)):
                    self.verify(d,sleep=None)
                saved=json.loads(checkpoint.read_text())
                self.assertEqual(saved["wait"]["reason"],"OBSERVATION_PENDING")
            finally:
                folder.chmod(0o700)
