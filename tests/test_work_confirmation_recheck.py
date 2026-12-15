"""Stored Work confirmation intent is not proof of present capability."""
from copy import deepcopy
import unittest

from autopilot.work_orchestration import work_dispatcher
import test_work_orchestration as fixtures


def evaluate(packet, native, julia, confirmation, authorized=True):
    return work_dispatcher(packet, authorized=authorized, native_available=native,
                           julia_available=julia, confirmation_required=confirmation)


class WorkConfirmationRecheckTest(unittest.TestCase):
    def test_waiting_intent_is_rechecked_against_current_capability(self):
        ready = fixtures.ready()
        waiting = evaluate(ready, True, True, True)
        self.assertEqual(waiting["state"], "AWAIT_PLATFORM_CONFIRMATION")
        self.assertEqual(waiting["route"], "NATIVE_WORK")
        self.assertEqual(waiting["attempts"], 0)
        before = deepcopy(waiting)

        unavailable = evaluate(waiting, False, False, False)
        self.assertEqual(unavailable["state"], "HANDOFF_READY")
        self.assertIsNone(unavailable["route"])
        self.assertIsNone(unavailable["workId"])
        self.assertEqual(unavailable["attempts"], 0)

        alternate = evaluate(waiting, False, True, True)
        self.assertEqual(alternate["state"], "AWAIT_PLATFORM_CONFIRMATION")
        self.assertEqual(alternate["route"], "JULIA_DELEGATION")
        self.assertEqual(alternate["attempts"], 0)
        self.assertIsNone(alternate["workId"])

        denied = evaluate(waiting, True, True, False, authorized=False)
        self.assertEqual(denied["state"], "BLOCKED")
        self.assertEqual(denied["attempts"], 0)
        self.assertIsNone(denied["workId"])
        for packet in (unavailable, alternate, denied):
            self.assertEqual(packet["operationKey"], before["operationKey"])
        self.assertEqual(waiting, before)
