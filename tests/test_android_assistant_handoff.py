import json
import unittest
from autopilot.android_assistant_handoff import parse_request, encode_reply


class AndroidAssistantHandoffTest(unittest.TestCase):
    def setUp(self):
        self.payload = {"schemaVersion": 1, "kind": "assistant.request",
                        "requestId": "12345678-abcd-1234-abcd-123456789abc", "command": "Sprawdź status"}

    def test_roundtrip(self):
        request = parse_request(json.dumps(self.payload).encode())
        reply = json.loads(encode_reply(request, "Testy w toku."))
        self.assertEqual(reply, {"schemaVersion": 1, "kind": "assistant.reply",
                                "requestId": self.payload["requestId"], "answer": "Testy w toku."})

    def test_rejects_bad_requests(self):
        for changes in ({"schemaVersion": True}, {"kind": "execute"},
                        {"requestId": "../bad"}, {"command": ""}, {"command": "😀" * 1001},
                        {"execute": True}):
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    parse_request(json.dumps(self.payload | changes).encode())
        duplicate = json.dumps(self.payload)[:-1] + ', "command": "duplicate"}'
        with self.assertRaises(ValueError):
            parse_request(duplicate.encode())

    def test_rejects_oversized_reply(self):
        request = parse_request(json.dumps(self.payload).encode())
        for answer in ("", "x" * 8001, "€" * 8000):
            with self.assertRaises(ValueError):
                encode_reply(request, answer)
