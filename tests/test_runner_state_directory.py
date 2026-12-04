"""AP-023: refuse shared/replaced state directories, including after executor."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from autopilot.runner import run

class RunnerStateDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.repo=self.root/"repo";self.repo.mkdir(mode=0o700)
        self.git("init","-b","main")
        self.git("config","user.name","Test")
        self.git("config","user.email","test@example.invalid")
        (self.repo/"README.md").write_text("initial")
        self.git("add","README.md");self.git("commit","-m","init")
        self.state=self.root/"state"
    def git(self,*args):
        return subprocess.check_output(["git",*args],cwd=self.repo,text=True,stderr=subprocess.STDOUT).strip()
    def test_existing_group_or_world_accessible_directory_refused(self):
        self.state.mkdir(mode=0o700)
        for mode in (0o755,0o770,0o777):
            self.state.chmod(mode)
            with self.subTest(mode=mode),patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":str(self.state)}),patch("autopilot.runner.invoke") as invoked:
                result=run(self.repo,"owner/repo","private work",1,1,1,dry_run=False)
                self.assertEqual(result["status"],"failed")
                self.assertFalse((self.state/"report.json").exists())
                invoked.assert_not_called()
    def test_private_directory_is_accepted(self):
        self.state.mkdir(mode=0o700)
        with patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":str(self.state)}):
            result=run(self.repo,"owner/repo","dry run",1,1,1)
        self.assertEqual(result["status"],"completed")
    def test_executor_cannot_replace_state_directory_and_commit(self):
        self.state.mkdir(mode=0o700)
        head=self.git("rev-parse","HEAD")
        backup=self.root/"original-state"
        def executor(prompt,cwd):
            self.state.rename(backup)
            self.state.mkdir(mode=0o700)
            (cwd/"README.md").write_text("changed")
            return {"summary":"edit","changed":True}
        with patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":str(self.state)}),patch("autopilot.runner.invoke",side_effect=executor):
            result=run(self.repo,"owner/repo","private task",1,1,1,dry_run=False)
        self.assertEqual(result["status"],"failed")
        self.assertEqual(self.git("rev-parse","HEAD"),head)
        self.assertFalse((self.state/"report.json").exists())
        self.assertTrue((backup/"checkpoint.json").exists())
    def test_executor_cannot_make_directory_shared_and_commit(self):
        self.state.mkdir(mode=0o700)
        head=self.git("rev-parse","HEAD")
        def executor(prompt,cwd):
            self.state.chmod(0o777)
            (cwd/"README.md").write_text("changed")
            return {"summary":"edit","changed":True}
        with patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":str(self.state)}),patch("autopilot.runner.invoke",side_effect=executor):
            result=run(self.repo,"owner/repo","private task",1,1,1,dry_run=False)
        self.assertEqual(result["status"],"failed")
        self.assertEqual(self.git("rev-parse","HEAD"),head)
        self.assertEqual(result["committed"],0)
