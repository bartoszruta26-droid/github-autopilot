"""Offline contract tests based on documented BrowserAct v3 responses."""
import unittest
from autopilot.browseract import reconcile_task

def file(**kw):
    return {"guid":"file-001","file_name":"voice.mp3","file_size":128,
            "status":"completed","progress":100,"expires_at":2000,
            "download_url":"https://example.invalid/signed?secret=hidden",**kw}

def observation(**kw):
    return {"task_id":"93001","status":"finished","download_files":[file()],
            "files_expires_at":3000,**kw}

class BrowserActContractTests(unittest.TestCase):
    def plan(self, obs=None, **kw):
        return reconcile_task("93001", observation() if obs is None else obs,
                              **{"authorized":True,"within_budget":True,
                                 "selected_guid":"file-001","now_ms":1000,**kw})

    def test_running_never_relaunches(self):
        for status in ("created","running","pausing"):
            self.assertEqual(self.plan(observation(status=status))["action"],"POLL_EXISTING")

    def test_paused_and_terminal(self):
        self.assertEqual(self.plan(observation(status="paused"))["action"],"REVIEW_PAUSED")
        for status in ("failed","canceled"):
            self.assertEqual(self.plan(observation(status=status))["action"],"REMOTE_FAILED")

    def test_missing_or_mismatched_task(self):
        for obs in ({},observation(task_id="other"),observation(status="unknown")):
            self.assertEqual(self.plan(obs)["action"],"RECONCILE")

    def test_no_authorization_and_no_budget(self):
        self.assertEqual(self.plan(authorized=False)["action"],"BLOCKED")
        self.assertEqual(self.plan(within_budget=False)["action"],"TIME_END")

    def test_requires_correlated_guid(self):
        self.assertEqual(self.plan(selected_guid=None)["action"],"CORRELATE_DOWNLOAD")
        self.assertEqual(self.plan(selected_guid="other")["action"],"RECONCILE")

    def test_duplicate_guid_rejected(self):
        self.assertEqual(self.plan(observation(download_files=[file(),file()]))["action"],"RECONCILE")

    def test_completed_file_metadata_only(self):
        result=self.plan()
        self.assertEqual(result["action"],"FETCH_SELECTED_DOWNLOAD")
        self.assertEqual(result["download"],{"guid":"file-001","file":"voice.mp3","bytes":128})
        self.assertNotIn("secret",str(result))

    def test_partial_download_not_fetched(self):
        for changes in ({"status":"downloading"},{"progress":99},{"progress":True}):
            self.assertEqual(self.plan(observation(download_files=[file(**changes)]))["action"],"VERIFY_DOWNLOAD")

    def test_invalid_file_rejected(self):
        for changes in ({"file_name":"../voice.mp3"},{"file_name":"voice.exe"},
                        {"file_size":True},{"file_size":0},{"file_size":2**29}):
            self.assertEqual(self.plan(observation(download_files=[file(**changes)]))["action"],"REJECT_DOWNLOAD")

    def test_expiry_uses_earliest_deadline(self):
        self.assertEqual(self.plan(now_ms=2000)["action"],"DOWNLOAD_EXPIRED")
        self.assertEqual(self.plan(observation(files_expires_at=999))["action"],"DOWNLOAD_EXPIRED")
        self.assertEqual(self.plan(now_ms=None)["action"],"VERIFY_EXPIRY")
        self.assertEqual(self.plan(observation(download_files=[file(expires_at="bad")]))["action"],"VERIFY_EXPIRY")

    def test_bad_arguments(self):
        for changes in ({"authorized":1},{"within_budget":1},{"now_ms":True},
                        {"selected_guid":"../bad"}):
            with self.assertRaises(ValueError):
                self.plan(**changes)
