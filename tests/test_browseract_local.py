"""Local CLI discovery does not imply browser control or session access."""
import subprocess
import unittest
from unittest.mock import patch
from autopilot.browseract_local import preflight

class LocalPreflightTests(unittest.TestCase):
    def test_denial_never_discovers_or_executes(self):
        with patch("autopilot.browseract_local.shutil.which") as which, \
             patch("autopilot.browseract_local.subprocess.run") as run:
            self.assertEqual(preflight(authorized=False,check_version=True),{"action":"BLOCKED"})
            which.assert_not_called()
            run.assert_not_called()

    def test_missing_cli_independent_audio_tools(self):
        with patch("autopilot.browseract_local.shutil.which",
                   side_effect=lambda n: None if n=="browser-act" else "/usr/bin/"+n), \
             patch("autopilot.browseract_local.subprocess.run") as run:
            p=preflight(authorized=True,check_version=True)
            self.assertEqual(p["action"],"CLI_MISSING")
            self.assertTrue(p["ffmpegAvailable"])
            self.assertFalse(p["sessionVerified"])
            run.assert_not_called()

    def test_discovery_only_no_process(self):
        with patch("autopilot.browseract_local.shutil.which",return_value="/bin/browser-act"), \
             patch("autopilot.browseract_local.subprocess.run") as run:
            p=preflight(authorized=True)
            self.assertEqual(p["action"],"CHECK_CLI_VERSION")
            self.assertFalse(p["versionVerified"])
            run.assert_not_called()

    def test_version_does_not_claim_control(self):
        with patch("autopilot.browseract_local.shutil.which",return_value="/bin/browser-act"), \
             patch("autopilot.browseract_local.subprocess.run") as run:
            run.return_value.stdout="browser-act 2.0.2"
            p=preflight(authorized=True,check_version=True)
            self.assertTrue(p["versionVerified"])
            self.assertFalse(p["browserControlVerified"])
            self.assertFalse(p["exportVerified"])
            self.assertEqual(p["action"],"READ_RUNTIME_GUIDE")
            self.assertEqual(p["guideCommand"],["browser-act","get-skills","core","--skill-version","2.0.2"])
            run.assert_called_once_with(["/bin/browser-act","--version"],check=True,timeout=5,
                capture_output=True,text=True,errors="replace")

    def test_failure_does_not_echo_output(self):
        with patch("autopilot.browseract_local.shutil.which",return_value="/bin/browser-act"), \
             patch("autopilot.browseract_local.subprocess.run") as run:
            run.side_effect=subprocess.TimeoutExpired("private",5,output="secret")
            self.assertEqual(preflight(authorized=True,check_version=True)["action"],"CLI_VERSION_FAILED")
            run.side_effect=None
            run.return_value.stdout="private secret"
            p=preflight(authorized=True,check_version=True)
            self.assertEqual(p["action"],"CLI_VERSION_UNRECOGNIZED")
            self.assertNotIn("secret",str(p))
