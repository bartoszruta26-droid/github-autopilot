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
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": state, "AUTOPILOT_EXECUTOR": ""}):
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



    def test_status_preserves_unstaged_path(self):
        from autopilot.runner import changes
        (self.root / "README.md").write_text("modified\n")
        self.assertEqual(changes(self.root), ["README.md"])

    def test_status_preserves_spaces_unicode_and_newlines(self):
        from autopilot.runner import changes
        names = [" leading.txt", "a space.txt", "żółć.txt", "line\nbreak.txt", "trailing.txt "]
        for name in names:
            (self.root / name).write_text("new\n")
        self.assertEqual(changes(self.root), sorted(names))

    def test_rename_includes_both_old_and_new_paths(self):
        from autopilot.runner import changes
        self.git("mv", "README.md", "renamed.md")
        self.assertEqual(changes(self.root), ["README.md", "renamed.md"])

    def test_external_executor_cannot_commit_without_runner(self):
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        def executor(prompt, cwd):
            (cwd / "README.md").write_text("external commit\n")
            self.git("add", "README.md")
            self.git("commit", "-m", "external")
            return {"summary": "external commit", "changed": False}
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": state}), \
                patch("autopilot.runner.invoke", side_effect=executor):
            result = run(self.root, "a/b", "Audit code", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["committed"], 0)
        self.assertNotEqual(result["head_sha"], head)
        self.assertIn("HEAD", result["error"])

    def test_literal_pathspec_file_is_staged_as_a_literal(self):
        name = ":(glob)*"
        def executor(prompt, cwd):
            (cwd / name).write_text("new\n")
            return {"summary": "new file", "changed": True}
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": state}), \
                patch("autopilot.runner.invoke", side_effect=executor):
            result = run(self.root, "a/b", "Audit code", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["committed"], 1)
        self.assertEqual(result["results"][0]["files"], [name])

    def test_rename_from_protected_path_is_not_committed(self):
        protected = self.root / ".github"
        protected.mkdir()
        (protected / "note.md").write_text("keep\n")
        self.git("add", ".github/note.md")
        self.git("commit", "-m", "protected")
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        def executor(prompt, cwd):
            self.git("mv", ".github/note.md", "note.md")
            return {"summary": "rename", "changed": True}
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": state}), \
                patch("autopilot.runner.invoke", side_effect=executor):
            result = run(self.root, "a/b", "Audit code", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["head_sha"], head)
        self.assertIn("protected", result["error"])


    def test_pre_staged_rename_can_be_committed(self):
        def executor(prompt, cwd):
            self.git("mv", "README.md", "renamed.md")
            return {"summary": "rename", "changed": True}
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": state}), \
                patch("autopilot.runner.invoke", side_effect=executor):
            result = run(self.root, "a/b", "Audit code", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["results"][0]["files"], ["README.md", "renamed.md"])

    def test_pre_staged_deletion_can_be_committed(self):
        def executor(prompt, cwd):
            self.git("rm", "README.md")
            return {"summary": "delete", "changed": True}
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": state}), \
                patch("autopilot.runner.invoke", side_effect=executor):
            result = run(self.root, "a/b", "Audit code", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["results"][0]["files"], ["README.md"])

    def test_unstaged_deletion_can_be_committed(self):
        def executor(prompt, cwd):
            (cwd / "README.md").unlink()
            return {"summary": "delete", "changed": True}
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": state}), \
                patch("autopilot.runner.invoke", side_effect=executor):
            result = run(self.root, "a/b", "Audit code", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["results"][0]["files"], ["README.md"])

    def test_same_commit_on_different_branch_is_detected(self):
        def executor(prompt, cwd):
            self.git("switch", "-c", "unexpected")
            return {"summary": "branch switch", "changed": False}
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": state}), \
                patch("autopilot.runner.invoke", side_effect=executor):
            result = run(self.root, "a/b", "Audit code", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "failed")
        self.assertIn("HEAD", result["error"])


    def test_unignored_state_directory_cannot_enter_real_work(self):
        def executor(prompt, cwd):
            (cwd / "README.md").write_text("new\n")
            return {"summary": "edit", "changed": True}
        with patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": str(self.state)}), \
                patch("autopilot.runner.invoke", side_effect=executor) as invoked:
            result = run(self.root, "a/b", "Private task text", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["committed"], 0)
        invoked.assert_not_called()
        self.assertFalse((self.state / "report.json").exists())
        self.assertIn("state", result["error"].lower())

    def test_ignored_state_directory_allows_real_work(self):
        (self.root / ".git/info/exclude").write_text("state/\n")
        def executor(prompt, cwd):
            (cwd / "README.md").write_text("new\n")
            return {"summary": "edit", "changed": True}
        with patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": str(self.state)}), \
                patch("autopilot.runner.invoke", side_effect=executor):
            result = run(self.root, "a/b", "Private task text", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["results"][0]["files"], ["README.md"])
        self.assertTrue((self.state / "report.json").exists())

    def test_state_directory_inside_git_metadata_is_refused(self):
        with patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": str(self.root / ".git/state")}), \
                patch("autopilot.runner.invoke") as invoked:
            result = run(self.root, "a/b", "Audit code", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "failed")
        invoked.assert_not_called()
        self.assertFalse((self.root / ".git/state").exists())

    def test_tracked_state_file_is_not_overwritten(self):
        self.state.mkdir(mode=0o700)
        original = "committed fixture\n"
        (self.state / "report.json").write_text(original)
        self.git("add", "state/report.json")
        self.git("commit", "-m", "tracked fixture")
        (self.root / ".git/info/exclude").write_text("state/\n")
        with patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": str(self.state)}), \
                patch("autopilot.runner.invoke") as invoked:
            result = run(self.root, "a/b", "Audit code", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "failed")
        invoked.assert_not_called()
        self.assertEqual((self.state / "report.json").read_text(), original)


    def test_executor_cannot_force_stage_private_report(self):
        (self.root / ".git/info/exclude").write_text("state/\n")
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        def executor(prompt, cwd):
            (cwd / "README.md").write_text("new\n")
            self.git("add", "-f", "state/report.json")
            return {"summary": "edit", "changed": True}
        with patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": str(self.state)}), \
                patch("autopilot.runner.invoke", side_effect=executor):
            result = run(self.root, "a/b", "Private task text", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["head_sha"], head)
        self.assertEqual(result["committed"], 0)

    def test_executor_cannot_remove_state_ignore_and_trigger_commit(self):
        (self.root / ".git/info/exclude").write_text("state/\n")
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        def executor(prompt, cwd):
            (cwd / "README.md").write_text("new\n")
            (cwd / ".git/info/exclude").write_text("")
            return {"summary": "edit", "changed": True}
        with patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": str(self.state)}), \
                patch("autopilot.runner.invoke", side_effect=executor):
            result = run(self.root, "a/b", "Private task text", 1, 1, 1, dry_run=False)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["head_sha"], head)
        self.assertEqual(result["committed"], 0)


    def test_runner_refuses_second_execution_on_same_worktree(self):
        from autopilot.concurrency import exclusive_file_lock, ResourceBusy
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": state}):
            with exclusive_file_lock(self.root / ".git/autopilot-run"):
                with self.assertRaises(ResourceBusy):
                    run(self.root, "a/b", "Audit code", 1, 1, 1)
            self.assertFalse((Path(state) / "report.json").exists())
            result = run(self.root, "a/b", "Audit code", 1, 1, 1)
            self.assertEqual(result["status"], "completed")

    def test_runner_refuses_competing_shared_state_writer(self):
        from autopilot.concurrency import exclusive_file_lock, ResourceBusy
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": state}):
            with exclusive_file_lock(Path(state) / "runner"):
                with self.assertRaises(ResourceBusy):
                    run(self.root, "a/b", "Audit code", 1, 1, 1)
            self.assertFalse((Path(state) / "report.json").exists())

    def test_runner_session_namespaces_do_not_overwrite_reports(self):
        from autopilot.concurrency import session_state_key
        import json
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": state}):
            for session, task in (("session-a", "Task A"), ("session-b", "Task B")):
                with patch.dict(os.environ, {"AUTOPILOT_SESSION_ID": session}):
                    result = run(self.root, "a/b", task, 1, 1, 1)
                    self.assertEqual(result["status"], "completed")
            for session, task in (("session-a", "Task A"), ("session-b", "Task B")):
                folder = Path(state) / session_state_key("a/b", "main", session)
                report = json.loads((folder / "report.json").read_text())
                self.assertEqual(report["task"], task)
            self.assertFalse((Path(state) / "report.json").exists())

    def test_branch_change_after_session_selection_stops_launch(self):
        from autopilot.runner import write_json

        def switch_after_report(path, data):
            write_json(path, data)
            if path.name == "report.json" and data["status"] == "running":
                self.git("switch", "-c", "other")

        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {
                "AUTOPILOT_STATE_DIR": state, "AUTOPILOT_SESSION_ID": "scoped"}), \
                patch("autopilot.runner.write_json", side_effect=switch_after_report), \
                patch("autopilot.runner.invoke") as invoked:
            result = run(self.root, "a/b", "Stay on selected branch", 1, 1, 1, dry_run=False)
            invoked.assert_not_called()
            self.assertEqual(result["status"], "failed")
            self.assertIn("Session branch changed", result["error"])

    def test_legacy_full_ref_session_state_blocks_new_execution(self):
        import hashlib
        import json
        from autopilot.concurrency import session_state_key
        session = "legacy-session"
        payload = json.dumps(["a/b", "refs/heads/main", session],
                             ensure_ascii=True, separators=(",", ":")).encode("ascii")
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {
                "AUTOPILOT_STATE_DIR": state, "AUTOPILOT_SESSION_ID": session}):
            root = Path(state)
            legacy = root / hashlib.sha256(payload).hexdigest()
            legacy.mkdir(mode=0o700)
            original = b'{"status":"running"}'
            receipt = legacy / "report.json"
            receipt.write_bytes(original)
            receipt.chmod(0o600)
            with patch("autopilot.runner.invoke") as invoked:
                result = run(self.root, "a/b", "Resume safely", 1, 1, 1)
            self.assertEqual(result["status"], "blocked")
            self.assertEqual(result["reason"], "LEGACY_SESSION_STATE_RECONCILIATION_REQUIRED")
            self.assertEqual(receipt.read_bytes(), original)
            self.assertFalse((root / session_state_key("a/b", "main", session)).exists())
            invoked.assert_not_called()

    def test_existing_real_report_and_checkpoint_never_overwritten(self):
        import json
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR": state}), \
                patch("autopilot.runner.invoke", return_value={"summary":"nothing", "changed":False}) as invoked:
            result = run(self.root, "a/b", "first", 1, 1, 1, dry_run=False)
            self.assertEqual(result["status"], "partial")
            root=Path(state)
            before={p.name:p.read_bytes() for p in (root/"report.json",root/"checkpoint.json")}
            for dry in (True,False):
                second=run(self.root,"a/b","second",1,1,1,dry_run=dry)
                self.assertEqual(second["reason"],"STATE_RECONCILIATION_REQUIRED")
                self.assertEqual(second["status"],"blocked")
                self.assertEqual({name:(root/name).read_bytes() for name in before},before)
            invoked.assert_called_once()

    def test_pending_intent_exists_before_executor_and_survives_failure(self):
        import json
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"AUTOPILOT_STATE_DIR":state}):
            def executor(prompt,cwd):
                cp=json.loads((Path(state)/"checkpoint.json").read_text())
                self.assertEqual(cp["phase"],"EXECUTOR_PENDING")
                self.assertEqual(cp["head_sha"],subprocess.check_output(
                    ["git","rev-parse","HEAD"],cwd=cwd,text=True).strip())
                raise RuntimeError("interrupted")
            with patch("autopilot.runner.invoke",side_effect=executor) as invoked:
                result=run(self.root,"a/b","task",1,1,1,dry_run=False)
                self.assertEqual(result["status"],"failed")
                cp=(Path(state)/"checkpoint.json").read_bytes()
                self.assertEqual(json.loads(cp)["phase"],"EXECUTOR_PENDING")
                self.assertEqual(run(self.root,"a/b","task",1,1,1,dry_run=False)["status"],"blocked")
                self.assertEqual((Path(state)/"checkpoint.json").read_bytes(),cp)
                invoked.assert_called_once()

    def test_orphan_checkpoint_blocks_new_execution(self):
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":state}):
            cp=Path(state)/"checkpoint.json"
            cp.write_text("{}")
            cp.chmod(0o600)
            with patch("autopilot.runner.invoke") as invoked:
                self.assertEqual(run(self.root,"a/b","task",1,1,1,dry_run=False)["status"],"blocked")
                invoked.assert_not_called()
            self.assertEqual(cp.read_text(),"{}")

    def test_dry_run_cannot_write_git_metadata(self):
        state=self.root/".git/state"
        with patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":str(state)}):
            self.assertEqual(run(self.root,"a/b","task",1,1,1)["status"],"failed")
        self.assertFalse(state.exists())

    def test_dry_run_cannot_overwrite_tracked_private_state(self):
        self.state.mkdir(mode=0o700)
        report=self.state/"report.json"
        report.write_text("tracked")
        report.chmod(0o600)
        self.git("add","state/report.json")
        self.git("commit","-m","fixture")
        with patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":str(self.state)}):
            self.assertEqual(run(self.root,"a/b","task",1,1,1)["status"],"failed")
        self.assertEqual(report.read_text(),"tracked")

    def test_rejects_symlink_hardlink_and_world_readable_state(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            target=root/"target"
            target.write_text("preserve")
            target.chmod(0o600)
            state=root/"state";state.mkdir(mode=0o700)
            p=state/"report.json"
            for kind in ("symlink","hardlink","readable"):
                if kind=="symlink":p.symlink_to(target)
                elif kind=="hardlink":os.link(target,p)
                else:p.write_text("not private");p.chmod(0o644)
                with self.subTest(kind=kind),patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":str(state)}):
                    self.assertEqual(run(self.root,"a/b","task",1,1,1)["status"],"failed")
                p.unlink()
            self.assertEqual(target.read_text(),"preserve")

    def test_durable_json_rejects_nonfinite_and_cleans_temporary_file(self):
        from autopilot.runner import write_json
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"report.json"
            write_json(p,{"ok":1})
            before=p.read_bytes()
            with self.assertRaises(ValueError):write_json(p,{"bad":float("nan")})
            self.assertEqual(p.read_bytes(),before)
            self.assertEqual(list(Path(folder).iterdir()),[p])

    def test_invalid_repo_segments_and_boolean_budget(self):
        for repo in ("./b","a/..",None):
            with self.assertRaises(ValueError):verify_repo(repo)
        for args in ({"passes":True},{"cycles":1.5},{"dry_run":1}):
            with self.assertRaises(ValueError):run(self.root,"a/b","task",**args)

    def test_executor_test_claim_is_not_independent_evidence(self):
        with tempfile.TemporaryDirectory() as state,patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":state}), \
                patch("autopilot.runner.invoke",return_value={"summary":"no change","changed":False,"tests":"PASS"}):
            result=run(self.root,"a/b","task",1,1,1,dry_run=False)
            self.assertEqual(result["results"][0]["test_evidence"],"UNVERIFIED_EXECUTOR_REPORT")


    def test_executor_timeout_defaults_to_180_seconds(self):
        from autopilot.runner import invoke
        with patch.dict(os.environ, {"AUTOPILOT_EXECUTOR": "/authorized/executor"}), \
                patch("autopilot.runner.subprocess.run") as process:
            process.return_value.stdout='{"summary":"no change","changed":false}'
            invoke("task", self.root)
            self.assertEqual(process.call_args.kwargs["timeout"],480)

    def test_executor_budget_clamped_to_remaining_session(self):
        from autopilot.runner import _EXECUTOR_TIMEOUT
        observed=[]
        def executor(prompt,cwd):
            observed.append(_EXECUTOR_TIMEOUT.get())
            return {"summary":"nothing","changed":False}
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":state}), \
                patch("autopilot.runner.invoke",side_effect=executor):
            result=run(self.root,"a/b","task",1,1,1,dry_run=False,minutes=1)
        self.assertEqual(result["status"],"partial")
        self.assertEqual(len(observed),1)
        self.assertTrue(1<=observed[0]<=50)
        self.assertEqual(_EXECUTOR_TIMEOUT.get(),480)

    def test_invalid_time_limits_rejected(self):
        for kw in ({"minutes":True},{"minutes":0},{"commit_seconds":481},{"commit_seconds":True}):
            with self.assertRaises(ValueError):
                run(self.root,"a/b","task",**kw)

    def test_expired_budget_prevents_executor(self):
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":state}), \
                patch("autopilot.runner.time.monotonic",side_effect=[0,60]), \
                patch("autopilot.runner.invoke") as invoked:
            result=run(self.root,"a/b","task",1,1,1,dry_run=False,minutes=1)
        self.assertEqual(result["reason"],"TIME_END_OR_DRAIN")
        self.assertEqual(result["committed"],0)
        invoked.assert_not_called()


    def test_explicit_ci_adapter_resumes_next_launch_only_after_pass(self):
        from autopilot.runner import LocalCIAdapter
        import datetime as dt
        now=dt.datetime(2026,12,5,tzinfo=dt.timezone.utc)
        seen=[]
        reads=[]
        sleeps=[]
        def executor(prompt,cwd):
            seen.append("execute")
            (cwd/"README.md").write_text(str(len(seen)))
            return {"summary":"edit","changed":True}
        def ref(repo, branch, timeout):
            return tuple(subprocess.check_output(["git","rev-parse",key],
                cwd=self.root,text=True).strip() for key in ("HEAD","HEAD^{tree}"))
        def observe(repo,branch,sha,timeout):
            reads.append(sha)
            pending=reads.count(sha)==1
            r=dict(id=101+len(seen),workflow_id=11,head_sha=sha,run_attempt=1,
                   status="queued" if pending else "completed",
                   conclusion=None if pending else "success",updated_at=now.isoformat())
            j=dict(id=201+len(seen),name="unit",run_id=r["id"],run_attempt=1,
                   head_sha=sha,status=r["status"],conclusion=r["conclusion"])
            return {11:dict(run=r,runAfter=dict(r),jobs=[j],jobsComplete=True)}
        def sleep(seconds):
            nonlocal now
            sleeps.append(seconds)
            now+=dt.timedelta(seconds=seconds)
        adapter=LocalCIAdapter(requirements={11:["unit"]},observe=observe,read_ref=ref)
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":state}), \
                patch("autopilot.runner.invoke",side_effect=executor), \
                patch("autopilot.runner.stamp",side_effect=lambda:now.isoformat()), \
                patch("autopilot.runner._ci_sleep",side_effect=sleep):
            result=run(self.root,"a/b","task",1,1,2,dry_run=False,ci_adapter=adapter)
        self.assertEqual(result["status"],"completed")
        self.assertEqual(result["committed"],2)
        self.assertEqual(sleeps,[10,5,10,5])
        self.assertEqual(reads,[reads[0],reads[0],reads[2],reads[2]])
        self.assertNotEqual(reads[0],reads[2])
        self.assertTrue(all(x["test_evidence"]=="EXACT_REQUIRED_CI_PASS" for x in result["results"]))

    def test_ci_adapter_stale_remote_stops_before_second_commit(self):
        from autopilot.runner import LocalCIAdapter
        def executor(prompt,cwd):
            (cwd/"README.md").write_text("new")
            return {"summary":"edit","changed":True}
        adapter=LocalCIAdapter(requirements={11:["unit"]},observe=lambda *args:{},
                               read_ref=lambda *args:("a"*40,"b"*40))
        with tempfile.TemporaryDirectory() as state,patch.dict(os.environ,{"AUTOPILOT_STATE_DIR":state}), \
                patch("autopilot.runner.invoke",side_effect=executor) as invoked:
            result=run(self.root,"a/b","task",1,1,2,dry_run=False,ci_adapter=adapter)
            import json
            cp=json.loads((Path(state)/"checkpoint.json").read_text())
        self.assertEqual(result["reason"],"STALE")
        self.assertEqual(result["committed"],1)
        self.assertEqual(cp["phase"],"WAIT_CI")
        self.assertEqual(cp["ci"]["state"],"STALE")
        invoked.assert_called_once()


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(os.name == "posix", "POSIX worker adapter required")
class ObservedExecutorAdapterTests(unittest.TestCase):
    def test_invoke_routes_to_observed_worker_only_with_reporter(self):
        from autopilot.runner import invoke, _EXECUTOR_REPORT, _EXECUTOR_TIMEOUT
        callback = lambda event: None
        rt = _EXECUTOR_REPORT.set(callback)
        tt = _EXECUTOR_TIMEOUT.set(17)
        try:
            with patch.dict(os.environ, {"AUTOPILOT_EXECUTOR":"/authorized/executor"}), \
                    patch("autopilot.runner.run_local_worker",return_value='{"summary":"no change","changed":false}') as worker:
                self.assertFalse(invoke("task",Path.cwd())["changed"])
                worker.assert_called_once_with(["/authorized/executor"],prompt="task",
                    cwd=Path.cwd(),timeout_seconds=17,on_event=callback)
        finally:
            _EXECUTOR_TIMEOUT.reset(tt)
            _EXECUTOR_REPORT.reset(rt)

    def test_wait_end_is_not_acceptance_evidence(self):
        from autopilot.runner import emit_executor_wait
        import io
        output=io.StringIO()
        with patch("sys.stderr",output):
            emit_executor_wait({"status":"WAIT_END","elapsedSeconds":10})
        self.assertIn("[WAIT_END]",output.getvalue())
        self.assertIn("not yet verified",output.getvalue())


class BoundedGitOperationTests(unittest.TestCase):
    def test_default_and_explicit_git_timeouts(self):
        from autopilot.runner import git, changes
        with patch("autopilot.runner.subprocess.run") as process:
            process.return_value.stdout="ok"
            self.assertEqual(git(Path.cwd(),"rev-parse","HEAD"),"ok")
            self.assertEqual(process.call_args.kwargs["timeout"],60)
            git(Path.cwd(),"commit","-m","fixture",timeout=17)
            self.assertEqual(process.call_args.kwargs["timeout"],17)
            process.return_value.stdout=b""
            self.assertEqual(changes(Path.cwd()),[])
            self.assertEqual(process.call_args.kwargs["timeout"],60)
            for bad in (False,0,481,2.5):
                with self.assertRaises(ValueError):
                    git(Path.cwd(),"status",timeout=bad)
            self.assertEqual(process.call_count,3)

    def test_timeout_redacts_args_and_is_not_replayed(self):
        from autopilot.runner import git, GitOperationTimeout
        failure=subprocess.TimeoutExpired(["git","private argument"],60,output=b"private output")
        with patch("autopilot.runner.subprocess.run",side_effect=failure) as process:
            with self.assertRaises(GitOperationTimeout) as exc:
                git(Path.cwd(),"status")
            process.assert_called_once()
        self.assertNotIn("private",str(exc.exception))
        self.assertIn("reconcile",str(exc.exception))
