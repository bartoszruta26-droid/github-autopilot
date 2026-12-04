import json
from pathlib import Path
import unittest

from autopilot.android_bridge_protocol import encode_request, encode_receipt, decode_message

FIXTURES = json.loads((Path(__file__).resolve().parents[1] /
                       "docs/contracts/mobywatel/bridge-v1.fixtures.json").read_text(encoding="utf-8"))
NOW = FIXTURES["observedAtMs"]
REQUEST = FIXTURES["request"]
RECEIPT = FIXTURES["receipt"]


class AndroidBridgeEncodingTest(unittest.TestCase):
    def test_request_roundtrip(self):
        self.assertEqual(decode_message(encode_request(REQUEST, NOW)), REQUEST)

    def test_receipt_roundtrip(self):
        self.assertEqual(decode_message(encode_receipt(RECEIPT, REQUEST, NOW)), RECEIPT)

    def test_denial_roundtrip(self):
        value = dict(RECEIPT, result={"kind": "error", "code": "DENIED"})
        self.assertEqual(decode_message(encode_receipt(value, REQUEST, NOW)), value)

    def test_invalid_request(self):
        with self.assertRaises(ValueError):
            encode_request(dict(REQUEST, command="shell"), NOW)

    def test_wrong_session(self):
        with self.assertRaises(ValueError):
            encode_receipt(dict(RECEIPT, sessionId="other"), REQUEST, NOW)

    def test_private_result(self):
        with self.assertRaises(ValueError):
            encode_receipt(dict(RECEIPT, result={"kind": "health", "data": "private"}), REQUEST, NOW)
