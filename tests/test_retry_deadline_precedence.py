"""The run deadline takes precedence over a recorded retry hold."""
from copy import deepcopy
import unittest

from autopilot.checkpoint import plan_resume
from autopilot.time_budget import make_retry_after, start_budget


class RetryDeadlinePrecedenceTests(unittest.TestCase):
    def test_deadline_overrides_active_hold_without_changing_checkpoint(self):
        started = "2026-12-17T00:00:00Z"
        deadline = "2026-12-17T00:01:00Z"
        for state in ("READY", "ACTIVE", "VERIFY"):
            checkpoint = {
                "version": 1, "repository": "owner/repo", "branch": "fix/fixture",
                "head": "a" * 40, "checkpointRevision": 0,
                "timeBudget": start_budget(started, until=deadline),
                "retryAfter": make_retry_after(started, 120, "fixture-retry"),
                "tasks": [{
                    "id": "sample", "state": state, "dependsOn": [],
                    "acceptance": ["test"], "evidence": [],
                    "operationKey": "sample-write", "attempts": 1,
                }],
            }
            original = deepcopy(checkpoint)
            for now, expected in (
                ("2026-12-17T00:00:59Z", "WAIT_RETRY_AFTER"),
                (deadline, "TIME_END"),
                ("2026-12-17T00:01:01Z", "TIME_END"),
            ):
                with self.subTest(state=state, now=now):
                    actual = plan_resume(checkpoint, observed_at=now,
                                         confirmed_operations=("sample-write",))
                    self.assertEqual(actual, {"action": expected, "taskId": None})
                    self.assertEqual(checkpoint, original)
