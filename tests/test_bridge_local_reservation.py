import unittest

from autopilot.bridge_replay_key import local_replay_digest
from autopilot.bridge_local_reservation import LocalReservationEvidence as E, assess_local_reservation


class LocalReservationTest(unittest.TestCase):
    def assess(self, observed_digest=None, status="RESERVED", principal="fixture", session="s", operation="o"):
        return assess_local_reservation(principal, session, operation, observed_digest, status)

    def setUp(self):
        self.key = local_replay_digest("fixture", "s", "o")

    def test_exact_statuses_are_not_execution(self):
        for status, expected in (("RESERVED", E.LOCAL_RESERVED), ("ALREADY_SEEN", E.LOCAL_ALREADY_SEEN),
                                 ("FULL", E.LOCAL_FULL), ("INVALID_KEY", E.LOCAL_REJECTED),
                                 ("UNAVAILABLE", E.LOCAL_UNAVAILABLE)):
            with self.subTest(status=status):
                self.assertIs(self.assess(self.key, status), expected)
        self.assertNotIn("DONE", [value.value for value in E])

    def test_wrong_digest_or_scope_is_unverified(self):
        for wrong in (None, "", "0" * 64, self.key.upper(), b"a" * 64, True, []):
            with self.subTest(wrong=wrong):
                self.assertIs(self.assess(wrong), E.UNVERIFIED)
        self.assertIs(self.assess(self.key, session="other"), E.UNVERIFIED)
        self.assertIs(self.assess(self.key, operation="other"), E.UNVERIFIED)
        self.assertIs(self.assess(self.key, principal="other"), E.UNVERIFIED)

    def test_unknown_status_is_unverified(self):
        for status in (None, True, 1, [], {}, "DONE", "reserved", "LIVE", "RESERVED "):
            with self.subTest(status=status):
                self.assertIs(self.assess(self.key, status), E.UNVERIFIED)

    def test_invalid_identity_is_unverified(self):
        for invalid in (None, "", "a:b", "ż", "a" * 65, True):
            self.assertIs(self.assess(self.key, principal=invalid), E.UNVERIFIED)
            self.assertIs(self.assess(self.key, session=invalid), E.UNVERIFIED)
            self.assertIs(self.assess(self.key, operation=invalid), E.UNVERIFIED)
