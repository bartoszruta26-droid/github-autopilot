"""Regression matrix: local reservation and receipt observations remain independent."""
import json
from pathlib import Path
import unittest

from autopilot.android_bridge_local_evidence import LocalBridgeEvidence, assess_local_observation
from autopilot.bridge_local_reservation import LocalReservationEvidence, assess_local_reservation
from autopilot.bridge_replay_key import local_replay_digest

ROOT = Path(__file__).resolve().parents[1] / "docs/contracts/mobywatel"
MANIFEST = (ROOT / "bridge-v1.local-manifest.json").read_bytes()
FIXTURE = json.loads((ROOT / "bridge-v1.fixtures.json").read_text(encoding="utf-8"))
REQUEST = FIXTURE["request"]
RECEIPT = FIXTURE["receipt"]
NOW = FIXTURE["observedAtMs"]
PRINCIPAL = "client-1"
KEY = local_replay_digest(PRINCIPAL, REQUEST["sessionId"], REQUEST["operationKey"])


def wire(value):
    return json.dumps(value).encode("ascii")


class LocalEvidenceSeparationTest(unittest.TestCase):
    def reservation(self, status, digest=KEY):
        return assess_local_reservation(PRINCIPAL, REQUEST["sessionId"],
                                        REQUEST["operationKey"], digest, status)

    def receipt(self, value, now=NOW, request=REQUEST):
        return assess_local_observation(MANIFEST, wire(request),
                                        None if value is None else wire(value), now)

    def test_reserved_and_already_seen_do_not_replace_missing_receipt(self):
        for status, expected in (("RESERVED", LocalReservationEvidence.LOCAL_RESERVED),
                                 ("ALREADY_SEEN", LocalReservationEvidence.LOCAL_ALREADY_SEEN)):
            with self.subTest(status=status):
                self.assertIs(self.reservation(status), expected)
                self.assertIs(self.receipt(None), LocalBridgeEvidence.NO_LOCAL_RECEIPT)

    def test_reservation_cannot_override_local_denial(self):
        for status in ("RESERVED", "ALREADY_SEEN", "FULL", "INVALID_KEY", "UNAVAILABLE"):
            with self.subTest(status=status):
                self.reservation(status)
                denied = dict(RECEIPT, result={"kind": "error", "code": "DENIED"})
                self.assertIs(self.receipt(denied), LocalBridgeEvidence.LOCAL_ERROR)

    def test_valid_local_receipt_does_not_verify_reservation(self):
        self.assertIs(self.receipt(RECEIPT), LocalBridgeEvidence.LOCAL_CORRELATED)
        for digest in (None, "0" * 64, local_replay_digest(PRINCIPAL, "other", REQUEST["operationKey"])):
            self.assertIs(self.reservation("RESERVED", digest), LocalReservationEvidence.UNVERIFIED)

    def test_old_receipt_remains_invalid_after_request_expiry_or_session_change(self):
        self.assertIs(self.reservation("ALREADY_SEEN"), LocalReservationEvidence.LOCAL_ALREADY_SEEN)
        self.assertIs(self.receipt(RECEIPT, now=REQUEST["expiresAtMs"]), LocalBridgeEvidence.INVALID_REQUEST)
        self.assertIs(self.receipt(RECEIPT, request=dict(REQUEST, sessionId="session-new")),
                      LocalBridgeEvidence.INVALID_RECEIPT)
