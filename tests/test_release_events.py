"""Exercise both release event paths without credentials or network access."""
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github/workflows/release-compatibility.yml").read_text()
SCRIPT = textwrap.dedent(WORKFLOW.split("run: |\n", 1)[1])


class ReleaseEvents(unittest.TestCase):
    def execute(self, event, number="", stale=False):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, body in {
                "git": """case "$1 $2" in
  'rev-parse HEAD') echo "$BASE_SHA" ;;
  'rev-parse FETCH_HEAD') echo "$FETCHED" ;;
  'fetch --no-tags') echo "$4" ;;
  *) exit 9 ;;
esac""",
                "python": 'echo "$@"',
            }.items():
                path = root / name
                path.write_text("#!/bin/sh\n" + body + "\n")
                path.chmod(0o700)
            env = dict(os.environ, PATH=folder + os.pathsep + os.environ["PATH"],
                       BASE_SHA="a"*40, HEAD_SHA="b"*40, PR_NUMBER=number,
                       EVENT_NAME=event, FETCHED=("c" if stale else "b")*40)
            return subprocess.run(["bash", "-c", SCRIPT], cwd=folder, env=env,
                                  text=True, capture_output=True)

    def test_event_contract(self):
        self.assertNotIn("pull_request_target:", WORKFLOW)
        self.assertIn("  push:", WORKFLOW)
        self.assertIn("  pull_request:", WORKFLOW)
        self.assertIn("contents: read", WORKFLOW)
        self.assertIn("github.event.pull_request.base.sha || github.event.before", WORKFLOW)
        self.assertIn("github.event.pull_request.head.sha || github.sha", WORKFLOW)

    def test_verified_sources(self):
        for event, number, ref in [("pull_request", "580", "refs/pull/580/head"),
                                   ("push", "", "b"*40)]:
            result = self.execute(event, number)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), [
                ref, "-I autopilot/release_compatibility.py --base " + "a"*40 + " --head " + "b"*40])

    def test_fail_closed(self):
        for args in [("push", "", True), ("pull_request", "580", True),
                     ("pull_request", "invalid"), ("unknown", "")]:
            result = self.execute(*args)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("release_compatibility.py", result.stdout)
