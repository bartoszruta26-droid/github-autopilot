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


    def test_plan_and_result_telemetry_are_separate(self):
        from autopilot.verbose import two_line_message
        events=[]
        with patch("autopilot.profile_runner.invoke", return_value={"summary":"nothing","changed":False}):
            self.call(execute=True,report=lambda status,detail,when: events.append(
                two_line_message(status,detail,observed_at=when)))
        self.assertIn("[VERBOSE 4] [PLAN]",events[0])
        self.assertTrue(any("[DEBUG 4] [OK]" in e and "VERIFY" in e for e in events))
        self.assertTrue(all(len(e.splitlines())==2 for e in events))

    def test_cli_default_only_selects_and_rejects_duplicate_config(self):
        from autopilot.profile_runner import main
        import io
        import json
        cfg=self.state/"roadmap.json"
        cfg.write_text(json.dumps({"roadmap":[["0.43.4","profile","AP-133"]],"repairIds":["AP-133"]}))
        args=["--repo","o/r","--worktree",str(self.worktree),"--checkpoint",str(self.path),"--roadmap",str(cfg)]
        with patch("autopilot.profile_runner.stamp",return_value=START), \
                patch("autopilot.profile_runner.run_profile_unit") as run, \
                patch("sys.stdout",io.StringIO()), patch("sys.stderr",io.StringIO()):
            run.return_value={"action":"EXECUTE"}
            self.assertEqual(main(args),0)
            self.assertFalse(run.call_args.kwargs["execute"])
            cfg.write_text('{"roadmap":[],"roadmap":[],"repairIds":[]}')
            self.assertEqual(main(args),2)
            self.assertEqual(run.call_count,1)


    def test_worker_observations_do_not_mark_local_effect_done(self):
        from autopilot.runner import _EXECUTOR_REPORT
        events=[]
        def executor(prompt,cwd):
            callback=_EXECUTOR_REPORT.get()
            self.assertTrue(callable(callback))
            callback({"status":"WAIT","elapsedSeconds":20})
            callback({"status":"WAIT_END","elapsedSeconds":21})
            return {"summary":"nothing","changed":False}
        with patch("autopilot.profile_runner.invoke",side_effect=executor):
            self.call(execute=True,report=lambda status,detail,when: events.append((status,detail)))
        self.assertIsNone(_EXECUTOR_REPORT.get())
        self.assertTrue(any(status=="WAIT" and "20s" in detail for status,detail in events))
        self.assertTrue(any(status=="WAIT_END" and "not yet verified" in detail for status,detail in events))
        self.assertEqual(load_checkpoint_file(self.path)["tasks"][0]["state"],"VERIFY")

    def test_command_drain_after_selection_is_terminal_without_claim(self):
        observations=iter((START,"2026-12-05T12:31:55Z"))
        with patch("autopilot.profile_runner.invoke") as invoked:
            result=self.call(execute=True,clock=observations.__next__)
            invoked.assert_not_called()
        self.assertEqual(result["action"],"TIME_DRAIN")
        self.assertTrue(result["terminal"])
        cp=load_checkpoint_file(self.path)
        self.assertEqual(cp["tasks"][0]["state"],"READY")
        self.assertEqual(cp["tasks"][0].get("attempts",0),0)
        self.assertEqual(cp["timeBudget"]["lastObservedAt"],"2026-12-05T12:31:55+00:00")

    def test_elapsed_local_admission_before_claim_preserves_ready(self):
        from types import SimpleNamespace
        monotonic=iter((0,3))
        with patch("autopilot.profile_runner.time",SimpleNamespace(monotonic=monotonic.__next__)), \
                patch("autopilot.profile_runner.invoke") as invoked:
            result=self.call(execute=True,commit_seconds=2)
            invoked.assert_not_called()
        self.assertEqual(result["action"],"RETRY_ADMISSION")
        self.assertFalse(result["terminal"])
        cp=load_checkpoint_file(self.path)
        self.assertEqual(cp["tasks"][0]["state"],"READY")
        self.assertNotIn("operationKey",cp["tasks"][0])
        self.assertEqual(cp["tasks"][0].get("attempts",0),0)

    def test_expiry_after_claim_before_invoke_releases_clean_claim(self):
        from types import SimpleNamespace
        monotonic=iter((0,0,3))
        with patch("autopilot.profile_runner.time",SimpleNamespace(monotonic=monotonic.__next__)), \
                patch("autopilot.profile_runner.invoke") as invoked:
            result=self.call(execute=True,commit_seconds=2)
            invoked.assert_not_called()
        self.assertEqual(result["action"],"RETRY_ADMISSION")
        self.assertFalse(result["terminal"])
        cp=load_checkpoint_file(self.path)
        self.assertEqual(cp["tasks"][0]["state"],"READY")
        self.assertEqual(cp["tasks"][0]["attempts"],1)
        self.assertTrue(cp["tasks"][0]["operationKey"].startswith("profile:"))
        self.assertEqual(cp["head"],self.head)
        self.assertEqual(cp["checkpointRevision"],result["checkpointRevision"])

    def test_expiry_after_claim_with_changed_worktree_keeps_active(self):
        from types import SimpleNamespace
        def report(status,detail,when):
            if status=="WAIT_INTENT":
                (self.worktree/"README.md").write_text("unexpected\n")
        monotonic=iter((0,0,3))
        with patch("autopilot.profile_runner.time",SimpleNamespace(monotonic=monotonic.__next__)), \
                patch("autopilot.profile_runner.invoke") as invoked:
            with self.assertRaises(RuntimeError):
                self.call(execute=True,commit_seconds=2,report=report)
            invoked.assert_not_called()
        self.assertEqual(load_checkpoint_file(self.path)["tasks"][0]["state"],"ACTIVE")

    def test_interrupted_commit_can_be_reconciled_without_replaying_executor(self):
        from autopilot.profile_recovery import recover_profile_commit
        from autopilot.profile_runner import save_checkpoint_file as original_save
        def executor(prompt,cwd):
            (cwd/"README.md").write_text("recovered\n")
            return {"summary":"edit","changed":True}
        def interrupted(cp,path,**kw):
            if cp["tasks"][0]["state"]=="VERIFY":
                raise OSError("interrupted before checkpoint write")
            return original_save(cp,path,**kw)
        with patch("autopilot.profile_runner.invoke",side_effect=executor) as invoked, \
                patch("autopilot.profile_runner.save_checkpoint_file",side_effect=interrupted):
            with self.assertRaisesRegex(OSError,"interrupted before checkpoint"):
                self.call(execute=True)
            invoked.assert_called_once()
        active=load_checkpoint_file(self.path)
        self.assertEqual(active["tasks"][0]["state"],"ACTIVE")
        head=git(self.worktree,"rev-parse","HEAD")
        key=active["tasks"][0]["operationKey"]
        kwargs=dict(expected_commit=head,expected_operation_key=key,
                    observed_at=START,authorized=True)
        for override in ({"expected_commit":"f"*40},{"expected_operation_key":"profile:"+"b"*64},
                         {"authorized":False}):
            with self.subTest(override=override),self.assertRaises((ValueError,PermissionError)):
                recover_profile_commit(self.worktree,"o/r",self.path,**{**kwargs,**override})
        self.assertEqual(load_checkpoint_file(self.path),active)
        (self.worktree/"README.md").write_text("unreviewed\n")
        with self.assertRaises(RuntimeError):
            recover_profile_commit(self.worktree,"o/r",self.path,**kwargs)
        git(self.worktree,"restore","README.md")
        result=recover_profile_commit(self.worktree,"o/r",self.path,**kwargs)
        self.assertEqual(result["action"],"VERIFY_REMOTE")
        cp=load_checkpoint_file(self.path)
        self.assertEqual(cp["tasks"][0]["state"],"VERIFY")
        self.assertEqual(cp["tasks"][0]["commitSha"],head)
        self.assertEqual(cp["head"],head)
        self.assertEqual(cp["profilePass"]["commitCounts"],{"AP-133":1})
        self.assertEqual(cp["timeBudget"]["deadlineAt"],active["timeBudget"]["deadlineAt"])
        self.assertEqual(cp["tasks"][0]["attempts"],active["tasks"][0]["attempts"])
        self.assertEqual(recover_profile_commit(self.worktree,"o/r",self.path,**kwargs)["action"],
                         "ALREADY_RECORDED")
        self.assertEqual(load_checkpoint_file(self.path),cp)
        with patch("autopilot.profile_runner.invoke") as invoked:
            self.assertEqual(self.call(execute=True)["action"],"VERIFY_REMOTE")
            invoked.assert_not_called()
        self.assertEqual(git(self.worktree,"rev-parse","HEAD"),head)

    def test_existing_opaque_operation_key_is_not_exposed_in_commit_message(self):
        cp=load_checkpoint_file(self.path)
        cp["checkpointRevision"]=1
        key="existing-private-operation-label"
        cp["tasks"][0]["operationKey"]=key
        save_checkpoint_file(cp,self.path,expected_revision=0)
        def executor(prompt,cwd):
            (cwd/"README.md").write_text("edit\n")
            return {"summary":"edit","changed":True}
        with patch("autopilot.profile_runner.invoke",side_effect=executor):
            result=self.call(execute=True)
        self.assertEqual(result["action"],"VERIFY_REMOTE")
        message=git(self.worktree,"show","-s","--format=%B","HEAD")
        self.assertNotIn(key,message)
        self.assertIn("AutoPilot-Operation-SHA256:",message)
        self.assertEqual(load_checkpoint_file(self.path)["tasks"][0]["operationKey"],key)

    def test_unrelated_child_commit_cannot_recover_active_task(self):
        from autopilot.profile_recovery import recover_profile_commit
        with patch("autopilot.profile_runner.invoke",side_effect=RuntimeError("interrupted")):
            with self.assertRaises(RuntimeError):
                self.call(execute=True)
        active=load_checkpoint_file(self.path)
        (self.worktree/"README.md").write_text("external edit\n")
        git(self.worktree,"add","README.md")
        git(self.worktree,"commit","-m","unrelated work")
        with self.assertRaisesRegex(ValueError,"does not bind"):
            recover_profile_commit(self.worktree,"o/r",self.path,
                expected_commit=git(self.worktree,"rev-parse","HEAD"),
                expected_operation_key=active["tasks"][0]["operationKey"],
                observed_at=START,authorized=True)
        self.assertEqual(load_checkpoint_file(self.path),active)

    def test_executor_cannot_replace_private_directory_with_copied_claim(self):
        import shutil
        backup = self.state.with_name("original-state")
        def executor(prompt, cwd):
            self.state.rename(backup)
            shutil.copytree(backup, self.state)
            (cwd / "README.md").write_text("changed")
            return {"summary":"edit", "changed":True}
        with patch("autopilot.profile_runner.invoke", side_effect=executor):
            with self.assertRaisesRegex(ValueError, "replaced"):
                self.call(execute=True)
        self.assertEqual(git(self.worktree, "rev-parse", "HEAD"), self.head)
        original = load_checkpoint_file(backup / "checkpoint.json")
        self.assertEqual(original["tasks"][0]["state"], "ACTIVE")


    def test_reporting_cannot_replace_directory_before_executor_invocation(self):
        import shutil
        backup=self.state.with_name("original-state")
        def report(status,detail,when):
            if status=="WAIT_INTENT":
                self.state.rename(backup)
                shutil.copytree(backup,self.state)
        with patch("autopilot.profile_runner.invoke") as invoked:
            with self.assertRaisesRegex(ValueError,"replaced"):
                self.call(execute=True,report=report)
            invoked.assert_not_called()
        self.assertEqual(git(self.worktree,"rev-parse","HEAD"),self.head)
        self.assertEqual(load_checkpoint_file(backup/"checkpoint.json")["tasks"][0]["state"],"ACTIVE")


    def test_profile_report_preserves_worker_watchdog_and_observed_timestamp(self):
        from autopilot.runner import _EXECUTOR_REPORT
        events=[]
        observed="2026-12-05T12:01:00+00:00"
        def executor(prompt,cwd):
            callback=_EXECUTOR_REPORT.get()
            callback({"status":"WAIT","elapsedSeconds":60,"observedAt":observed,
                      "watchdogPhase":"RECOVERY","quietSeconds":60,
                      "remainingSeconds":420,"nextAction":"REVIEW_FALLBACK",
                      "semanticProgressVerified":False})
            callback({"status":"WAIT_END","elapsedSeconds":61})
            return {"summary":"nothing","changed":False}
        with patch("autopilot.profile_runner.invoke",side_effect=executor):
            self.call(execute=True,report=lambda *args:events.append(args))
        wait=next(row for row in events if row[0]=="WAIT")
        self.assertEqual(wait[2],observed)
        for term in ("watchdog=RECOVERY","quiet=60s","remaining=420s","nextAction=REVIEW_FALLBACK"):
            self.assertIn(term,wait[1])
        self.assertIsNone(next(row for row in events if row[0]=="WAIT_END")[2])
        self.assertEqual(load_checkpoint_file(self.path)["tasks"][0]["state"],"VERIFY")


    def test_git_commit_timeout_preserves_active_claim_and_does_not_retry(self):
        from autopilot.runner import GitOperationTimeout
        calls=[]
        def executor(prompt,cwd):
            (cwd/"README.md").write_text("changed")
            return {"summary":"edit","changed":True}
        def bounded_git(cwd,*args,**kwargs):
            if args[0]=="commit":
                calls.append(kwargs["timeout"])
                raise GitOperationTimeout("Local Git operation timed out; reconcile effect")
            return git(cwd,*args,**kwargs)
        with patch("autopilot.profile_runner.invoke",side_effect=executor) as invoked, \
                patch("autopilot.profile_runner.git",side_effect=bounded_git):
            with self.assertRaises(GitOperationTimeout):
                self.call(execute=True,commit_seconds=30)
            self.assertEqual(len(calls),1)
            self.assertTrue(1<=calls[0]<=30)
            cp=load_checkpoint_file(self.path)
            self.assertEqual(cp["tasks"][0]["state"],"ACTIVE")
            self.assertEqual(cp["tasks"][0]["attempts"],1)
            self.assertEqual(cp["head"],self.head)
            invoked.assert_called_once()
        self.assertEqual(git(self.worktree,"rev-parse","HEAD"),self.head)


class ProfileUnitStartupTelemetryTests(unittest.TestCase):
    def test_initial_observed_time_precedes_roadmap_read_even_on_failure(self):
        import io
        from autopilot.profile_runner import main
        with tempfile.TemporaryDirectory() as cwd:
            path=Path(cwd)
            args=["--repo","o/r","--worktree",cwd,"--checkpoint",str(path/"checkpoint.json"),
                  "--roadmap",str(path/"missing.json")]
            stream=io.StringIO()
            def read_roadmap(_):
                header=stream.getvalue().splitlines()[0] if stream.getvalue() else ""
                self.assertIn("[2026-12-05T13:00:00+01:00] [VERBOSE 4] [PLAN]",header)
                raise OSError("fixture failure")
            with patch("autopilot.profile_runner.stamp",side_effect=[
                    START,"2026-12-05T12:00:01Z"]), \
                    patch("autopilot.profile_runner._read_roadmap",side_effect=read_roadmap), \
                    patch("sys.stderr",stream),patch("sys.stdout",io.StringIO()):
                self.assertEqual(main(args),2)
            self.assertIn("[2026-12-05T13:00:01+01:00] [DEBUG 4] [ERR]",stream.getvalue())


    def test_shared_local_renderer_does_not_invent_missing_timestamp(self):
        import io
        from autopilot.runner import emit_executor_wait
        with patch("sys.stderr",io.StringIO()) as stderr, patch("autopilot.runner.stamp") as clock:
            emit_executor_wait({"status":"WAIT","elapsedSeconds":20})
            self.assertIn("TIME_UNKNOWN",stderr.getvalue())
            clock.assert_not_called()
