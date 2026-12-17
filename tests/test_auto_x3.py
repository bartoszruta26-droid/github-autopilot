import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from autopilot.auto_x3 import PHASES, run, command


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
