import unittest

from autopilot import android_bridge_protocol as p

REQUEST = dict(protocolVersion="1.0", requestId="request-1", sessionId="session-1",
               operationKey="op-1", target="mobywatel", command="health",
               issuedAtMs=1000, expiresAtMs=2000, arguments={})
RECEIPT = {k: REQUEST[k] for k in p.IDENTITY} | dict(completedAtMs=1100, result={"kind": "health"})


class FreshnessTests(unittest.TestCase):
    def test_freshness(self):
        cases = [(1100, True), (1999, True), (2000, False), (2001, False),
                 (1099, False), (-1, False), (True, False)]
        for now, expected in cases:
            with self.subTest(now=now):
                self.assertIs(p.valid_live_receipt(RECEIPT, REQUEST, now), expected)

    def test_historical_correlation_preserved(self):
        self.assertTrue(p.valid_receipt(RECEIPT, REQUEST, 2001))

    def test_wrong_session_rejected(self):
        self.assertFalse(p.valid_live_receipt(dict(RECEIPT, sessionId="other"), REQUEST, 1100))

    def test_denial_is_correlated_not_success(self):
        denied = dict(RECEIPT, result={"kind": "error", "code": "DENIED"})
        self.assertTrue(p.valid_live_receipt(denied, REQUEST, 1100))
        self.assertEqual(denied["result"]["kind"], "error")
