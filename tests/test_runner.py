import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from autopilot.runner import run, verify_repo


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        (self.root / "README.md").write_text("hello\n")
        self.git("add", "README.md")
        self.git("commit", "-m", "init")
        self.state = self.root / "state"

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def test_validate_name(self):
        self.assertEqual(verify_repo("a/b"), "a/b")
        for value in ["a", "a/b/c", "a;rm -rf /"]:
            with self.assertRaises(ValueError):
                verify_repo(value)

    def test_eight_stages(self):
        with patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": str(self.state)}):
            result = run(self.root, "a/b", "Audit code", passes=2, cycles=2, launches=2)
        self.assertEqual(result["planned"], 8)
        self.assertEqual(len(result["results"]), 8)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["committed"], 0)
        self.assertTrue((self.state / "report.json").is_file())
        self.assertTrue((self.state / "checkpoint.json").is_file())

    def test_no_executor_fails_safely(self):
        with patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": str(self.state), "AUTOPILOT_EXECUTOR": ""}):
            result = run(self.root, "a/b", "Audit code", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["committed"], 0)

    def test_dirty_worktree(self):
        (self.root / "README.md").write_text("modified\n")
        with self.assertRaises(RuntimeError):
            run(self.root, "a/b", "Audit code")

    def test_bounded_iterations(self):
        with self.assertRaises(ValueError):
            run(self.root, "a/b", "Audit code", passes=4, cycles=4, launches=4)


if __name__ == "__main__":
    unittest.main()
