"""Cooperative wait classifications use elapsed time through an offset fold."""
import unittest

from autopilot.live_clock import wait_diagnostic, wait_heartbeat


class WaitOffsetFoldTest(unittest.TestCase):
    def test_backwards_wall_clock_does_not_erase_forward_wait(self):
        start = "2026-10-25T02:59:40+02:00"
        first = "2026-10-25T02:59:55+02:00"
        current = "2026-10-25T02:00:10+01:00"
        args = dict(started_at=start, last_progress_at=start,
                    last_observed_at=first, observed_at=current, write_pending=True)
        signal = wait_diagnostic(**args)
        self.assertEqual(signal["phase"],"STALL")
        self.assertEqual(signal["elapsedSeconds"],30)
        self.assertEqual(signal["idleSeconds"],30)
        self.assertEqual(signal["lastObservedAt"],"2026-10-25T01:00:10+00:00")
        self.assertEqual(signal["nextAction"],"RECONCILE_WRITE")
        self.assertFalse(signal["failureProven"])
        self.assertEqual(signal["transportState"],"UNKNOWN")

        paused = wait_diagnostic(**args, planned_wait=True)
        self.assertEqual((paused["phase"],paused["nextAction"]),
                         ("PLANNED_WAIT","RESPECT_WAIT"))
        self.assertEqual(paused["elapsedSeconds"],30)
        self.assertFalse(paused["idleLimitReached"])

    def test_heartbeat_at_boundary_retains_new_local_offset(self):
        start = "2026-10-25T02:59:40+02:00"
        result = wait_heartbeat(
            wait_started_at=start, integration="fixture", last_emitted_at=start,
            last_observed_at=start, observed_at="2026-10-25T02:00:10+01:00",
            interval_seconds=30, ascii_only=True, planned_wait=True,
        )
        marker = result["marker"]
        self.assertEqual(marker["waitingSeconds"],30)
        self.assertEqual(marker["diagnosticPhase"],"PLANNED_WAIT")
        self.assertIn("02:00:10+01:00",marker["text"])
        self.assertEqual(marker["transportState"],"UNKNOWN")
        self.assertFalse(marker["failureProven"])
