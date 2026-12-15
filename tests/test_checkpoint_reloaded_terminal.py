"""A finished local checkpoint still needs current observations after reload."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autopilot.checkpoint import load_checkpoint_file, plan_resume, save_checkpoint_file


class ReloadedTerminalCheckpointTests(unittest.TestCase):
    def test_completed_local_tasks_do_not_bypass_the_hold_or_head_check(self):
        head = "a"*40
        cp = {
            "version": 1, "repository": "example/project", "branch": "work",
            "head": head, "checkpointRevision": 0,
            "retryAfter": {"observedAt": "2026-12-15T12:00:00Z",
                           "notBefore": "2026-12-15T12:02:00Z",
                           "evidenceId": "synthetic-hold"},
            "tasks": [
                {"id": "review", "state": "DONE", "dependsOn": [],
                 "acceptance": ["review fixture"], "evidence": ["fixture-review-proof"]},
                {"id": "verify", "state": "DONE", "dependsOn": ["review"],
                 "acceptance": ["verify fixture"], "evidence": ["fixture-verify-proof"]},
            ],
        }
        cases = [
            (None, head, "OBSERVE_CLOCK"),
            ("2026-12-15T12:01:59.999999Z", head, "WAIT_RETRY_AFTER"),
            ("2026-12-15T12:02:00Z", None, "OBSERVE_HEAD"),
            ("2026-12-15T12:02:00Z", "b"*40, "RECONCILE_HEAD"),
            ("2026-12-15T12:02:00Z", head, "COMPLETE"),
        ]
        with TemporaryDirectory() as work:
            path = Path(work) / "checkpoint.json"
            save_checkpoint_file(cp, path)
            persisted = path.read_bytes()
            for at, seen, action in cases:
                with self.subTest(observed_at=at, observed_head=seen):
                    loaded = load_checkpoint_file(path)
                    unchanged = deepcopy(loaded)
                    self.assertEqual(plan_resume(loaded, observed_head=seen, observed_at=at),
                                     {"action": action, "taskId": None})
                    self.assertEqual(loaded, unchanged)
                    self.assertEqual(path.read_bytes(), persisted)
