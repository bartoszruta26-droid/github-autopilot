import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class ReleaseWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.text=(ROOT/".github/workflows/github-release.yml").read_text()
    def test_only_explicit_release_request(self):
        self.assertIn("'release/request/**'",self.text)
        self.assertIn("'.autopilot-release/request.json'",self.text)
        for trigger in ("pull_request:", "pull_request_target:", "schedule:", "workflow_run:"):
            self.assertNotIn(trigger,self.text)
    def test_narrow_permissions_and_serialization(self):
        self.assertIn("permissions:\n  contents: read\n  actions: read",self.text)
        self.assertEqual(self.text.count("contents: write"),1)
        self.assertIn("cancel-in-progress: false",self.text)
        self.assertIn("timeout-minutes: 10",self.text)
        self.assertIn("persist-credentials: false",self.text)
    def test_gate_before_mutation(self):
        self.assertLess(self.text.index("Validate request-only commit"),self.text.index("Publish exact verified prerelease"))
        for check in ('rev-list","--parents"', 'diff","--name-status"', 'git/ref/heads/main','HEAD^^{tree}', 'validate_request(r)'):
            self.assertIn(check,self.text)
    def test_explicit_publish_command_and_no_secret_interpolation(self):
        self.assertIn("python -m publication.github_release --request .autopilot-release/request.json --publish",self.text)
        self.assertNotIn("secrets.",self.text)
        self.assertNotIn("continue-on-error",self.text)
