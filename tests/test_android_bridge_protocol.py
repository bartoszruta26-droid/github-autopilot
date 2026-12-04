import json
from pathlib import Path
import unittest

from autopilot.android_bridge_protocol import decode_message, valid_request, valid_receipt

FIXTURES = json.loads((Path(__file__).resolve().parents[1] /
                       "docs/contracts/mobywatel/bridge-v1.fixtures.json").read_text(encoding="utf-8"))
NOW = FIXTURES["observedAtMs"]
REQUEST = FIXTURES["request"]
RECEIPT = FIXTURES["receipt"]


class AndroidBridgeProtocolTest(unittest.TestCase):
    def test_request_fixtures(self):
        for case in FIXTURES["requestCases"]:
            with self.subTest(case=case["name"]):
                self.assertIs(valid_request(case["value"], NOW), case["valid"])

    def test_receipt_fixtures(self):
        for case in FIXTURES["receiptCases"]:
            with self.subTest(case=case["name"]):
                self.assertIs(valid_receipt(case["value"], REQUEST, NOW), case["valid"])

    def test_reject_noninteger_or_nonobject_requests(self):
        for value in (dict(REQUEST, issuedAtMs=True), dict(REQUEST, issuedAtMs=1_000_000.0), None):
            with self.subTest(value=value):
                self.assertFalse(valid_request(value, NOW))

    def test_reject_noninteger_or_nonobject_receipts(self):
        for value in (dict(RECEIPT, completedAtMs=True), None):
            with self.subTest(value=value):
                self.assertFalse(valid_receipt(value, REQUEST, NOW))

    def test_decode(self):
        self.assertEqual(decode_message(json.dumps(REQUEST).encode()), REQUEST)

    def test_reject_invalid_wire(self):
        cases = [b'{"a":1,"a":2}', b'{"a":{"b":1,"\\u0062":2}}', b'{"a":1.0}', b'{"a":NaN}',
                 b'{"a":Infinity}', b'[]', b'{}{}', b'\xff', b'\xef\xbb\xbf{}', b' ' * 4097,
                 b'{"a":' + b'[' * 1500 + b']' * 1500 + b'}', 'not bytes',
                 b'{"a":{"b":{"c":{"d":1}}}}']
        for value in cases:
            with self.subTest(value=repr(value)[:80]):
                with self.assertRaises(ValueError):
                    decode_message(value)

    def test_receipt_requires_valid_request(self):
        self.assertFalse(valid_receipt(RECEIPT, dict(REQUEST, arguments={"private": "data"}), NOW))

    def test_receipt_can_be_checked_after_expiry(self):
        self.assertTrue(valid_receipt(RECEIPT, REQUEST, 1_060_100))

