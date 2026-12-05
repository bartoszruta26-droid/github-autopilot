"""Real temporary Git worktree tests; the external executor is a fixture."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from autopilot.checkpoint import save_checkpoint_file, load_checkpoint_file
from autopilot.profile_runner import run_profile_unit
from autopilot.runner import git
from autopilot.time_budget import start_budget

START = "2026-12-05T12:00:00Z"


class ProfileRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.worktree = root / "repo"
        self.worktree.mkdir()
        self.state = root / "state"
        self.state.mkdir(mode=0o700)
        self.path = self.state / "checkpoint.json"
        for args in (("init", "-b", "work"), ("config", "user.name", "Test"),
                     ("config", "user.email", "test@example.invalid")):
            git(self.worktree, *args)
        (self.worktree / "README.md").write_text("initial\n")
        git(self.worktree, "add", "README.md")
        git(self.worktree, "commit", "-m", "initial")
        self.head = git(self.worktree, "rev-parse", "HEAD")
        save_checkpoint_file(dict(repository="o/r", branch="work", head=self.head,
            timeBudget=start_budget(START, minutes=32), checkpointRevision=0,
            tasks=[dict(id="AP-133", state="READY", dependsOn=[], acceptance=["test"],
                        evidence=[])]), self.path)

    def call(self, **kw):
        return run_profile_unit(self.worktree, "o/r", self.path,
            **dict({"roadmap":[("0.43.4","profile","AP-133")],
                    "repair_ids":["AP-133"],"clock":lambda:START}, **kw))

    def test_explicit_plan_never_invokes_executor(self):
        with patch("autopilot.profile_runner.invoke") as invoked:
            self.assertEqual(self.call()["action"], "EXECUTE")
            invoked.assert_not_called()
        self.assertEqual(load_checkpoint_file(self.path)["tasks"][0]["state"], "READY")

    def test_commit_is_verify_and_second_call_does_not_repeat(self):
        def executor(prompt, cwd):
            self.assertEqual(load_checkpoint_file(self.path)["tasks"][0]["state"], "ACTIVE")
            (cwd / "README.md").write_text("changed\n")
            return {"summary":"edit", "changed":True}
        with patch("autopilot.profile_runner.invoke", side_effect=executor) as invoked:
            result = self.call(execute=True)
            self.assertEqual(result["action"], "VERIFY_REMOTE")
            cp = load_checkpoint_file(self.path)
            self.assertEqual(cp["tasks"][0]["state"], "VERIFY")
            self.assertEqual(cp["head"], git(self.worktree, "rev-parse", "HEAD"))
            self.assertEqual(cp["profilePass"]["commitCounts"], {"AP-133":1})
            self.assertEqual(self.call(execute=True)["action"], "VERIFY_REMOTE")
            invoked.assert_called_once()

    def test_interruption_preserves_active_claim(self):
        with patch("autopilot.profile_runner.invoke", side_effect=RuntimeError("interrupted")) as invoked:
            with self.assertRaises(RuntimeError):
                self.call(execute=True)
            self.assertEqual(self.call(execute=True)["action"], "RECONCILE_ACTIVE")
            invoked.assert_called_once()
        self.assertEqual(load_checkpoint_file(self.path)["tasks"][0]["attempts"], 1)

    def test_no_change_is_not_done(self):
        with patch("autopilot.profile_runner.invoke", return_value={"summary":"nothing","changed":False}):
            self.assertEqual(self.call(execute=True)["localEffect"], "NO_CHANGE")
        self.assertEqual(load_checkpoint_file(self.path)["tasks"][0]["state"], "VERIFY")
        self.assertEqual(git(self.worktree, "rev-parse", "HEAD"), self.head)

    def test_wrong_branch_or_expired_budget_never_calls_executor(self):
        with patch("autopilot.profile_runner.invoke") as invoked:
            self.assertEqual(self.call(execute=True,clock=lambda:"2026-12-05T12:32:00Z")["action"],"TIME_END")
            git(self.worktree, "switch", "-c", "wrong")
            with self.assertRaises(ValueError):
                self.call(execute=True)
            invoked.assert_not_called()
