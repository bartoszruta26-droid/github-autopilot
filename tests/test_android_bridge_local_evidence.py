import json
from pathlib import Path
import unittest

from autopilot.android_bridge_protocol import IDENTITY
from autopilot.android_bridge_local_evidence import LocalBridgeEvidence as E, assess_local_observation

ROOT = Path(__file__).resolve().parents[1] / "docs/contracts/mobywatel"
MANIFEST = (ROOT / "bridge-v1.local-manifest.json").read_bytes()
REQUEST = dict(protocolVersion="1.0", requestId="req-1", sessionId="session-1",
               operationKey="op-1", target="mobywatel", command="health",
               issuedAtMs=1000, expiresAtMs=2000, arguments={})
RECEIPT = {k: REQUEST[k] for k in IDENTITY} | dict(completedAtMs=1100, result={"kind": "health"})


def wire(value):
    return json.dumps(value).encode("ascii")


class LocalEvidenceTest(unittest.TestCase):
    def assess(self, manifest=MANIFEST, request=wire(REQUEST), receipt=wire(RECEIPT), now=1100):
        return assess_local_observation(manifest, request, receipt, now)

    def test_static_result_never_claims_remote_done(self):
        self.assertIs(self.assess(), E.LOCAL_CORRELATED)
        self.assertNotIn("DONE", [x.value for x in E])
        self.assertNotIn("LIVE", [x.value for x in E])

    def test_local_denial_is_not_success(self):
        for code in ("DENIED", "UNAVAILABLE", "INVALID_REQUEST", "CANCELLED"):
            with self.subTest(code=code):
                self.assertIs(self.assess(receipt=wire(dict(RECEIPT, result={"kind": "error", "code": code}))), E.LOCAL_ERROR)

    def test_unknown_or_missing_manifest_blocks_assessment(self):
        value = json.loads(MANIFEST)
        for manifest in (None, b"{}", wire(dict(value, transport="HTTPS")),
                         wire(dict(value, capabilities={"health": "DEVICE"}))):
            with self.subTest(manifest=manifest):
                self.assertIs(self.assess(manifest=manifest), E.INVALID_MANIFEST)

    def test_invalid_or_expired_request_blocks_assessment(self):
        for request in (None, b"{}", wire(dict(REQUEST, command="shell")),
                        wire(dict(REQUEST, arguments={"private": "data"}))):
            with self.subTest(request=request):
                self.assertIs(self.assess(request=request), E.INVALID_REQUEST)
        self.assertIs(self.assess(now=2000), E.INVALID_REQUEST)

    def test_missing_receipt_is_not_success(self):
        self.assertIs(self.assess(receipt=None), E.NO_LOCAL_RECEIPT)

    def test_wrong_or_malformed_receipt(self):
        for receipt in (b"", b"{}", wire(dict(RECEIPT, sessionId="other")),
                        wire(dict(RECEIPT, completedAtMs=1101)),
                        wire(dict(RECEIPT, result={"kind": "health", "private": "data"}))):
            with self.subTest(receipt=receipt):
                self.assertIs(self.assess(receipt=receipt), E.INVALID_RECEIPT)

    def test_capabilities_correlation(self):
        request = dict(REQUEST, command="capabilities")
        receipt = dict(RECEIPT, command="capabilities", result={"kind": "capabilities"})
        self.assertIs(self.assess(request=wire(request), receipt=wire(receipt)), E.LOCAL_CORRELATED)
