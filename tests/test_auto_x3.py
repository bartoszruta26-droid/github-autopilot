import io
from contextlib import redirect_stdout
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from autopilot.auto_x3 import PHASES, run, command, main, file_digest, digest


class AutoX3(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.plan = Path(tmp.name) / "plan"
        self.state = self.plan.with_name("state")
        self.tasks = [dict(id=p, phase=p, run=[sys.executable, "-c", "pass"]) for p in PHASES]

    def execute(self):
        self.plan.write_text(json.dumps(self.tasks))
        return run(self.plan, self.state)

    def test_bad_flags_rejected_before_first_command(self):
        for flag in ("readonly", "idempotent"):
            for value in ("false", 1, None):
                with self.subTest(flag=flag, value=value), patch("autopilot.auto_x3.command") as cmd:
                    self.tasks[-1] = dict(self.tasks[-1], **{flag: value})
                    with self.assertRaises(ValueError):
                        self.execute()
                    cmd.assert_not_called()
                    self.assertFalse(self.state.exists())
                    del self.tasks[-1][flag]

    def test_invalid_dependencies_and_commands(self):
        for fields in ({"needs": "repair"}, {"run": [""]}, {"verify": ["x" + chr(0)]}):
            previous = self.tasks[-1]
            self.tasks[-1] = dict(previous, **fields)
            with self.assertRaises(ValueError):
                self.execute()
            self.tasks[-1] = previous

    def snapshot(self):
        original = self.state.read_bytes()
        output = io.StringIO()
        with patch("autopilot.auto_x3.command") as cmd, redirect_stdout(output):
            self.assertEqual(main(["--status", str(self.state)]), 0)
            cmd.assert_not_called()
        self.assertEqual(original, self.state.read_bytes())
        return json.loads(output.getvalue())

    def test_status_completed(self):
        self.assertEqual(self.execute(), 0)
        data = self.snapshot()
        self.assertTrue(data["complete"])
        self.assertIsNone(data["nextPhase"])
        self.assertEqual(data["completedPhases"], list(PHASES))

    def test_status_after_interruption(self):
        with patch("autopilot.auto_x3.command", side_effect=[(0, 1), (1, 1)]):
            self.assertEqual(self.execute(), 2)
        data = self.snapshot()
        self.assertFalse(data["complete"])
        self.assertEqual(data["completedPhases"], ["repair"])
        self.assertEqual(data["nextPhase"], "develop")
        self.assertEqual(data["jobs"]["develop"]["status"], "blocked")

    def test_streaming_hash_matches_original(self):
        for raw in (b"", b"x" * (512 * 1024 + 3)):
            self.plan.write_bytes(raw)
            self.assertEqual(file_digest(self.plan), digest(raw))

    def test_missing_audit_does_not_stop_independent_job(self):
        self.tasks[0].update(readonly=True, audit_inputs=[str(self.state) + ".missing"])
        self.tasks[1]["phase"] = "repair"
        self.assertEqual(self.execute(), 2)
        jobs = self.snapshot()["jobs"]
        self.assertEqual(jobs["repair"]["status"], "blocked")
        self.assertEqual(jobs["develop"]["status"], "done")

    def test_changed_input_not_accepted(self):
        path = self.plan.with_name("input")
        path.write_text("before")
        self.tasks[0].update(readonly=True, audit_inputs=[str(path)])
        def mutate(*args):
            path.write_text("after")
            return 0, 1
        with patch("autopilot.auto_x3.command", side_effect=mutate):
            self.assertEqual(self.execute(), 2)
        self.assertEqual(self.snapshot()["jobs"]["repair"]["status"], "blocked")
        self.assertFalse(json.loads(self.state.read_text())["cache"])

    def test_resume(self):
        self.assertEqual(self.execute(), 0)
        before = self.state.read_bytes()
        self.assertEqual(list(json.loads(before)["passes"]), list(PHASES))
        self.assertEqual(self.execute(), 0)
        self.assertEqual(before, self.state.read_bytes())
        self.tasks.pop()
        with self.assertRaises(ValueError):
            self.execute()

    def test_cache(self):
        for task in self.tasks:
            task.update(readonly=True, audit_inputs=[str(self.plan)])
        self.execute()
        self.assertEqual(json.loads(self.state.read_text())["passes"]["develop"]["cached"], 1)

    def test_pending_ci(self):
        self.tasks[0]["verify"] = ["check"]
        with patch("autopilot.auto_x3.command", side_effect=[(0,1),(75,1),(0,1),(0,1),(0,1)]) as mock:
            self.assertEqual(self.execute(), 0)
            self.assertEqual(mock.call_count, 5)
            self.assertEqual(mock.call_args_list[2].args[0], ["check"])

    def test_failure(self):
        with patch("autopilot.auto_x3.command", return_value=(124,1)) as mock:
            self.assertEqual(self.execute(), 2)
            self.assertEqual(mock.call_count, 1)
            data = json.loads(self.state.read_text())
            data["jobs"]["repair"]["status"] = "running"
            self.state.write_text(json.dumps(data))
            self.assertEqual(self.execute(), 2)
            self.assertEqual(mock.call_count, 1)
            self.assertEqual(json.loads(self.state.read_text())["jobs"]["repair"]["status"], "uncertain")

    def test_retry_limit(self):
        self.tasks[0]["readonly"] = True
        with patch("autopilot.auto_x3.command", return_value=(75,1)) as mock:
            self.assertEqual(self.execute(), 2)
            self.assertEqual(mock.call_count, 4)

    def test_parallel(self):
        import threading
        barrier = threading.Barrier(2, timeout=3)
        for i in range(2):
            self.tasks[i].update(phase="repair", resources=[str(i)])
        self.tasks[2].update(needs=["repair", "develop"])
        def worker(argv, timeout):
            if argv[0] != "last":
                barrier.wait()
            return 0, 1
        self.tasks[2]["run"] = ["last"]
        with patch("autopilot.auto_x3.command", worker):
            self.assertEqual(self.execute(), 0)

    def test_watchdog(self):
        self.assertEqual(command([sys.executable, "-c", "import time;time.sleep(5)"], .05)[0], 124)

    def test_dependency(self):
        self.tasks[0]["needs"] = ["develop"]
        with self.assertRaises(ValueError):
            self.execute()


class RepeatCommand(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = str(Path(tmp.name) / "series")

    def invoke(self, count=15, *argv):
        with redirect_stdout(io.StringIO()):
            return main(["--repeat", str(count), self.state, "--", *argv])

    def test_exact_count_argv_and_no_replay(self):
        argv = ("tool", "--status", "a b", ";", "$HOME")
        with patch("autopilot.auto_x3.command", return_value=(0, 0)) as cmd:
            self.assertEqual(self.invoke(15, *argv), 0)
            self.assertEqual(self.invoke(15, *argv), 0)
            self.assertEqual(cmd.call_count, 15)
            self.assertTrue(all(call.args[0] == list(argv) for call in cmd.call_args_list))

    def test_stop_on_first_failure_no_automatic_retry(self):
        with patch("autopilot.auto_x3.command", side_effect=[(0, 1), (75, 1)]) as cmd:
            self.assertEqual(self.invoke(12, "tool"), 2)
            self.assertEqual(self.invoke(12, "tool"), 2)
            self.assertEqual(cmd.call_count, 2)
            data = json.loads(Path(self.state).read_text())
            self.assertEqual(list(data["passes"]), ["repeat-1"])
            self.assertEqual(data["jobs"]["repeat-2"]["status"], "blocked")

    def test_resume_from_verified_boundary(self):
        from autopilot.auto_x3 import status
        with patch("autopilot.auto_x3.command", return_value=(0, 0)) as cmd:
            self.invoke(5, "tool")
            data = json.loads(Path(self.state).read_text())
            for i in (4, 5):
                del data["passes"][f"repeat-{i}"]
                del data["jobs"][f"repeat-{i}"]
            Path(self.state).write_text(json.dumps(data))
            self.assertEqual(status(self.state)["completed"], 3)
            cmd.reset_mock()
            self.assertEqual(self.invoke(5, "tool"), 0)
            self.assertEqual(cmd.call_count, 2)
            self.assertEqual(status(self.state)["completed"], 5)

    def test_uncertain_operation_stops_series(self):
        with patch("autopilot.auto_x3.command", side_effect=RuntimeError("interruption")) as cmd:
            with self.assertRaises(RuntimeError):
                self.invoke(3, "tool")
            self.assertEqual(self.invoke(3, "tool"), 2)
            self.assertEqual(cmd.call_count, 1)
            data = json.loads(Path(self.state).read_text())
            self.assertEqual(data["jobs"]["repeat-1"]["status"], "uncertain")

    def test_bounds_and_command_binding(self):
        from autopilot.auto_x3 import repeat
        with patch("autopilot.auto_x3.command", return_value=(0, 0)) as cmd:
            for count in (0, -1, 101, True):
                with self.assertRaises(ValueError):
                    repeat(["tool"], count, self.state)
            self.invoke(1, "tool")
            for argv, count in ((["other"], 1), (["tool"], 2)):
                with self.assertRaises(ValueError):
                    repeat(argv, count, self.state)
            self.assertEqual(cmd.call_count, 1)

    def test_scheduled_pause_resume_and_deadline(self):
        from autopilot.auto_x3 import repeat, status
        with patch("autopilot.auto_x3.command", return_value=(0, 0)) as cmd:
            self.assertEqual(repeat(["tool"], 15, self.state, pause_after=5), 3)
            deadline = json.loads(Path(self.state).read_text())["deadline"]
            self.assertTrue(status(self.state)["paused"])
            self.assertEqual(status(self.state)["completed"], 5)
            self.assertEqual(repeat(["tool"], 15, self.state), 3)
            with self.assertRaises(ValueError):
                repeat(["other"], 15, self.state, resume=True)
            self.assertEqual(cmd.call_count, 5)
            self.assertEqual(repeat(["tool"], 15, self.state, resume=True), 0)
            self.assertEqual(cmd.call_count, 15)
            self.assertEqual(deadline, json.loads(Path(self.state).read_text())["deadline"])
            self.assertFalse(status(self.state)["paused"])

    def test_requested_pause_during_execution(self):
        from autopilot.auto_x3 import request_pause, status, repeat
        def worker(*args):
            request_pause(self.state)
            request_pause(self.state)
            self.assertTrue(status(self.state)["pauseRequested"])
            return 0, 1
        with patch("autopilot.auto_x3.command", side_effect=worker) as cmd:
            self.assertEqual(repeat(["tool"], 3, self.state), 3)
            self.assertEqual(cmd.call_count, 1)
        self.assertTrue(status(self.state)["paused"])
        self.assertEqual(status(self.state)["completed"], 1)
        with patch("autopilot.auto_x3.command", return_value=(0, 1)) as cmd:
            self.assertEqual(repeat(["tool"], 3, self.state, resume=True), 0)
            self.assertEqual(cmd.call_count, 2)

    def test_refuse_expired_resume(self):
        from autopilot.auto_x3 import repeat
        with patch("autopilot.auto_x3.command", return_value=(0, 0)) as cmd:
            repeat(["tool"], 2, self.state, pause_after=1)
            with patch("autopilot.auto_x3.time.time", return_value=10**12), self.assertRaises(ValueError):
                repeat(["tool"], 2, self.state, resume=True)
            self.assertEqual(cmd.call_count, 1)

    def test_invalid_pause_options_never_launch(self):
        from autopilot.auto_x3 import repeat
        with patch("autopilot.auto_x3.command") as cmd:
            for n in (0, 3, -1, True):
                with self.assertRaises(ValueError):
                    repeat(["tool"], 3, self.state, pause_after=n)
            with self.assertRaises(ValueError):
                repeat(["tool"], 3, self.state, resume=True)
            cmd.assert_not_called()
