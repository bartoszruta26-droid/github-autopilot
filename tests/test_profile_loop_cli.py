import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from autopilot.profile_loop_cli import main, make_local_verifier
from autopilot.time_budget import start_budget

START="2026-12-05T12:00:00Z"


class ProfileLoopCLITests(unittest.TestCase):
    def test_bad_arguments_have_timestamped_diagnostic_without_argument_value(self):
        import io
        args = ["--repo", "o/r", "--worktree", "/tmp/work",
                "--checkpoint", "/tmp/checkpoint.json", "--roadmap", "/tmp/roadmap.json"]
        for tail in (["--commit-seconds", "private-argument"], ["--private-argument"]):
            with self.subTest(tail=tail), \
                    patch("autopilot.profile_loop_cli.stamp", return_value=START), \
                    patch("autopilot.profile_loop_cli.run_profile_loop") as run, \
                    patch("sys.stderr", io.StringIO()) as err, \
                    patch("sys.stdout", io.StringIO()) as out, \
                    self.assertRaises(SystemExit) as exc:
                main(args + tail)
            self.assertEqual(exc.exception.code, 2)
            self.assertIn("[2026-12-05T13:00:00+01:00] [DEBUG 4] [ERR]", err.getvalue())
            self.assertIn("--help", err.getvalue())
            self.assertNotIn("private-argument", err.getvalue())
            self.assertEqual(out.getvalue(), "")
            run.assert_not_called()

    def test_missing_arguments_report_unknown_when_clock_missing(self):
        import io
        with patch("autopilot.profile_loop_cli.stamp", return_value=None), \
                patch("sys.stderr", io.StringIO()) as err, \
                self.assertRaises(SystemExit) as exc:
            main([])
        self.assertEqual(exc.exception.code, 2)
        self.assertIn("[TIME_UNKNOWN] [DEBUG 4] [ERR]", err.getvalue())

    def test_plan_and_explicit_later_commit_limit(self):
        with tempfile.TemporaryDirectory() as cwd:
            path=Path(cwd)
            roadmap=path/"roadmap.json"
            roadmap.write_text('{"roadmap":[],"repairIds":[]}')
            args=["--repo","o/r","--worktree",cwd,"--checkpoint",str(path/"checkpoint.json"),
                  "--roadmap",str(roadmap),"--later-commits","12"]
            import io
            with patch("autopilot.profile_loop_cli.run_profile_loop",return_value={"status":"PLAN_ONLY"}) as loop, \
                    patch("sys.stdout",io.StringIO()),patch("sys.stderr",io.StringIO()):
                self.assertEqual(main(args),0)
                self.assertEqual(loop.call_args.kwargs["later_commits"],12)
                self.assertFalse(loop.call_args.kwargs["execute"])
                self.assertEqual(main(args+["--verify-executable","/missing"]),2)
                loop.assert_called_once()

    @unittest.skipUnless(os.name=="posix","POSIX verifier executable required")
    def test_verifier_uses_minimal_bound_request_and_explicit_budget(self):
        with tempfile.TemporaryDirectory() as cwd:
            path=Path(cwd)/"verifier"
            path.write_text("#!/bin/sh\nexit 0\n")
            path.chmod(0o700)
            cp={"repository":"o/r","branch":"work","head":"a"*40,"checkpointRevision":2,
                "sessionId":"s","timeBudget":start_budget(START,minutes=32),
                "tasks":[{"id":"a","operationKey":"key","commitSha":"a"*40,"acceptance":["criterion"]},
                         {"id":"private-other","acceptance":["private"]}]}
            with patch.dict(os.environ,{"AUTOPILOT_EXECUTOR":str(path)}):
                with self.assertRaises(ValueError):
                    make_local_verifier(path,worktree=cwd)
            with patch.dict(os.environ,{"AUTOPILOT_EXECUTOR":""}), \
                    patch("autopilot.profile_loop_cli.run_local_worker",return_value="null") as worker:
                verifier=make_local_verifier(path,worktree=cwd,clock=lambda:START)
                self.assertIsNone(verifier(cp,"a"))
                req=json.loads(worker.call_args.kwargs["prompt"])["request"]
                self.assertEqual(req["taskId"],"a")
                self.assertEqual(req["deadlineAt"],cp["timeBudget"]["deadlineAt"])
                self.assertNotIn("private-other",repr(req))
                self.assertEqual(worker.call_args.kwargs["timeout_seconds"],480)

    def test_profiler_records_first_confirmed_startup_emission(self):
        import io
        from autopilot.operation_profiler import OperationProfiler
        with tempfile.TemporaryDirectory() as cwd:
            path = Path(cwd)
            roadmap = path / "roadmap.json"
            roadmap.write_text('{"roadmap":[],"repairIds":[]}')
            args = ["--repo", "o/r", "--worktree", cwd, "--checkpoint",
                    str(path / "checkpoint.json"), "--roadmap", str(roadmap)]
            for emitted, expected in ((True, 5), (False, None)):
                with self.subTest(emitted=emitted):
                    now = [0]
                    def factory():
                        return OperationProfiler(clock_ns=lambda: now[0])
                    def report(*args):
                        now[0] = 5_000_000
                        return emitted
                    def run(*args, **kwargs):
                        self.assertEqual(kwargs["profiler"].summary()["firstLocalEmissionMs"],
                                         expected)
                        return {"status": "PLAN_ONLY"}
                    with patch("autopilot.profile_loop_cli.OperationProfiler", side_effect=factory), \
                            patch("autopilot.profile_loop_cli.emit_profile_status", side_effect=report), \
                            patch("autopilot.profile_loop_cli.run_profile_loop", side_effect=run), \
                            patch("sys.stdout", io.StringIO()):
                        self.assertEqual(main(args), 0)

    def test_explicit_reentry_reuses_parsed_options(self):
        import io
        with tempfile.TemporaryDirectory() as cwd:
            path=Path(cwd)
            roadmap=path/"roadmap.json"
            roadmap.write_text('{"roadmap":[],"repairIds":[]}')
            args=["--repo","o/r","--worktree",cwd,"--checkpoint",str(path/"checkpoint.json"),
                  "--roadmap",str(roadmap),"--repeat-until-deadline","--max-steps","1",
                  "--later-commits","12"]
            with patch("autopilot.profile_loop_cli.run_profile_command",
                       create=True,return_value={"status":"PLAN_ONLY"}) as command, \
                    patch("sys.stdout",io.StringIO()),patch("sys.stderr",io.StringIO()):
                self.assertEqual(main(args),0)
                command.assert_called_once()
                self.assertEqual(command.call_args.kwargs["later_commits"],12)
                self.assertEqual(command.call_args.kwargs["max_steps"],1)
                self.assertFalse(command.call_args.kwargs["execute"])

    def test_execute_defaults_to_repeat_and_can_opt_out(self):
        import io
        with tempfile.TemporaryDirectory() as cwd:
            path=Path(cwd)
            roadmap=path/"roadmap.json"
            roadmap.write_text('{"roadmap":[],"repairIds":[]}')
            args=["--repo","o/r","--worktree",cwd,"--checkpoint",str(path/"checkpoint.json"),
                  "--roadmap",str(roadmap),"--execute"]
            with patch("autopilot.profile_loop_cli.run_profile_command",return_value={"status":"COMPLETE"}) as repeat, \
                    patch("autopilot.profile_loop_cli.run_profile_loop",return_value={"status":"COMPLETE"}) as single, \
                    patch("sys.stdout",io.StringIO()),patch("sys.stderr",io.StringIO()):
                self.assertEqual(main(args),0)
                self.assertEqual(repeat.call_args.kwargs["commit_seconds"],480)
                self.assertIsNone(repeat.call_args.kwargs["later_commits"])
                self.assertIsNone(repeat.call_args.kwargs["commits"])
                self.assertIsNone(repeat.call_args.kwargs["versions"])
                self.assertEqual(repeat.call_args.kwargs["max_steps"],144)
                single.assert_not_called()
                self.assertEqual(main(args+["--single-batch","--commit-seconds","180"]),0)
                self.assertEqual(single.call_args.kwargs["commit_seconds"],180)
                repeat.assert_called_once()


    @unittest.skipUnless(os.name=="posix","POSIX verifier executable required")
    def test_verifier_respects_explicit_shorter_limit_and_remaining_deadline(self):
        with tempfile.TemporaryDirectory() as cwd:
            path=Path(cwd)/"verifier"
            path.write_text("#!/bin/sh\nexit 0\n")
            path.chmod(0o700)
            cp={"repository":"o/r","branch":"work","head":"a"*40,"checkpointRevision":2,
                "sessionId":"s","timeBudget":start_budget(START,minutes=45),
                "tasks":[{"id":"a","operationKey":"key","commitSha":"a"*40,"acceptance":["criterion"]}]}
            with patch.dict(os.environ,{"AUTOPILOT_EXECUTOR":""}), \
                    patch("autopilot.profile_loop_cli.run_local_worker",return_value="null") as worker:
                for now, expected in ((START,180),("2026-12-05T12:44:00Z",50)):
                    verifier=make_local_verifier(path,worktree=cwd,clock=lambda:now,
                                                 commit_seconds=180)
                    self.assertIsNone(verifier(cp,"a"))
                    self.assertEqual(worker.call_args.kwargs["timeout_seconds"],expected)
                for invalid in (True,0,481):
                    with self.assertRaises(ValueError):
                        make_local_verifier(path,worktree=cwd,commit_seconds=invalid)
                worker.reset_mock()
                verifier=make_local_verifier(path,worktree=cwd,
                    clock=lambda:"2026-12-05T12:44:51Z",commit_seconds=180)
                self.assertIsNone(verifier(cp,"a"))
                worker.assert_not_called()


    def test_cli_explicit_five_development_passes_routes_to_command(self):
        import io
        with tempfile.TemporaryDirectory() as cwd:
            path=Path(cwd)
            roadmap=path/"roadmap.json"
            roadmap.write_text('{"roadmap":[],"repairIds":[]}')
            args=["--repo","o/r","--worktree",cwd,"--checkpoint",str(path/"checkpoint.json"),
                  "--roadmap",str(roadmap),"--execute","--development-passes","5"]
            with patch("autopilot.profile_loop_cli.run_profile_command",
                       return_value={"status":"PASS_LIMIT"}) as command, \
                    patch("sys.stdout",io.StringIO()),patch("sys.stderr",io.StringIO()):
                self.assertEqual(main(args),1)
                self.assertEqual(command.call_args.kwargs["development_passes"],5)
                self.assertEqual(main(args+["--single-batch"]),2)
                command.assert_called_once()


    def test_cli_repeat_pass_cycles_requires_count_and_routes_to_command(self):
        import io
        with tempfile.TemporaryDirectory() as cwd:
            path=Path(cwd)
            roadmap=path/"roadmap.json"
            roadmap.write_text('{"roadmap":[],"repairIds":[]}')
            args=["--repo","o/r","--worktree",cwd,"--checkpoint",str(path/"checkpoint.json"),
                  "--roadmap",str(roadmap),"--execute","--repeat-pass-cycles"]
            with patch("autopilot.profile_loop_cli.run_profile_command",
                       return_value={"status":"COMPLETE"}) as command, \
                    patch("sys.stdout",io.StringIO()),patch("sys.stderr",io.StringIO()):
                self.assertEqual(main(args),2)
                command.assert_not_called()
                self.assertEqual(main(args+["--development-passes","5"]),0)
                self.assertTrue(command.call_args.kwargs["repeat_pass_cycles"])
                self.assertEqual(command.call_args.kwargs["development_passes"],5)


class ReconciliationStartupTelemetryTests(unittest.TestCase):
    def test_profile_entrypoints_use_same_diagnostic_for_invalid_arguments(self):
        import io
        from autopilot import profile_runner, profile_recovery
        for module, observed, expected in ((profile_runner, START, "2026-12-05T13:00:00+01:00"),
                                           (profile_recovery, None, "TIME_UNKNOWN")):
            with self.subTest(entrypoint=module.__name__):
                with patch.object(module, "stamp", return_value=observed), \
                        patch("sys.stderr", io.StringIO()) as err, \
                        patch("sys.stdout", io.StringIO()) as out, \
                        self.assertRaises(SystemExit) as exc:
                    module.main(["--synthetic-unrecognized"])
                self.assertEqual(exc.exception.code, 2)
                self.assertIn(f"[{expected}] [DEBUG 4] [ERR]", err.getvalue())
                self.assertIn("--help", err.getvalue())
                self.assertNotIn("--synthetic-unrecognized", err.getvalue())
                self.assertEqual(out.getvalue(), "")

    def test_profile_help_remains_on_stdout_and_exits_successfully(self):
        import io
        from autopilot import profile_runner, profile_recovery, profile_loop_cli
        for module in (profile_runner, profile_recovery, profile_loop_cli):
            with self.subTest(entrypoint=module.__name__):
                with patch("sys.stderr", io.StringIO()) as err, \
                        patch("sys.stdout", io.StringIO()) as out, \
                        self.assertRaises(SystemExit) as exc:
                    module.main(["--help"])
                self.assertEqual(exc.exception.code, 0)
                self.assertIn("--repo", out.getvalue())
                self.assertEqual(err.getvalue(), "")

    def test_recovery_failure_has_real_clock_gap_and_does_not_expose_arguments(self):
        import io
        from autopilot.profile_recovery import main
        args=["--repo","o/r","--worktree","/tmp/work","--checkpoint","/tmp/state/checkpoint.json",
              "--expected-commit","a"*40,"--operation-key","private-operation","--execute"]
        ticks=["2026-12-05T12:00:00Z","2026-12-05T12:00:01Z",
               "2026-12-05T12:01:06Z"]
        with patch("autopilot.profile_recovery.stamp",side_effect=ticks), \
                patch("autopilot.profile_recovery.recover_profile_commit",
                      side_effect=ValueError("private payload")) as recover, \
                patch("sys.stderr",io.StringIO()) as err,patch("sys.stdout",io.StringIO()) as out:
            self.assertEqual(main(args),2)
            recover.assert_called_once()
            self.assertEqual(recover.call_args.kwargs["observed_at"],ticks[1])
            self.assertIn("[2026-12-05T13:00:00+01:00] [VERBOSE 4] [PLAN]",err.getvalue())
            self.assertIn("[2026-12-05T13:01:06+01:00] [DEBUG 4] [ERR]",err.getvalue())
            self.assertIn("reportObservationGap=66s",err.getvalue())
            self.assertNotIn("private payload",err.getvalue())
            self.assertNotIn("private-operation",err.getvalue())
            self.assertEqual(out.getvalue(),"")

    def test_recovery_success_is_not_new_task_acceptance(self):
        import io
        from autopilot.profile_recovery import main
        args=["--repo","o/r","--worktree","/tmp/work","--checkpoint","/tmp/state/checkpoint.json",
              "--expected-commit","a"*40,"--operation-key","private-operation","--execute"]
        receipt={"action":"VERIFY_REMOTE","commitSha":"a"*40,"taskId":"a","checkpointRevision":3}
        with patch("autopilot.profile_recovery.stamp",return_value="2026-12-05T12:00:00Z"), \
                patch("autopilot.profile_recovery.recover_profile_commit",return_value=receipt), \
                patch("sys.stderr",io.StringIO()) as err,patch("sys.stdout",io.StringIO()) as out:
            self.assertEqual(main(args),0)
            self.assertIn("VERIFY_REMOTE; no new task acceptance",err.getvalue())
            self.assertEqual(json.loads(out.getvalue()),receipt)
