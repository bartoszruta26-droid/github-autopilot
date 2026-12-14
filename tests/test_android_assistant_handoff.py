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

    def test_android_share_reply_wire_fixture(self):
        request = parse_request(json.dumps(self.payload).encode("utf-8"))
        self.assertNotIn("Sprawdź status", repr(request))
        result = encode_reply(request, "Syntetyczna odpowiedź")
        self.assertEqual(json.loads(result), {
            "schemaVersion": 1, "kind": "assistant.reply",
            "requestId": "12345678-abcd-1234-abcd-123456789abc",
            "answer": "Syntetyczna odpowiedź",
        })
        self.assertLessEqual(len(result), 16384)

    def test_reply_contains_only_text_and_correlation(self):
        request = parse_request(json.dumps(self.payload).encode("utf-8"))
        result = json.loads(encode_reply(request, "Testowy wynik"))
        self.assertEqual(set(result), {"schemaVersion", "kind", "requestId", "answer"})
        self.assertNotIn("command", result)

    def test_recipient_hints_are_not_wire_identity(self):
        for label in ("ChatGPT", "GitHub AutoPilot", "Julia (Dot)"):
            with self.subTest(label=label):
                raw = json.dumps(self.payload).encode("utf-8")
                request = parse_request(raw)
                reply = json.loads(encode_reply(request, "Wynik testowy"))
                self.assertEqual(reply["requestId"], self.payload["requestId"])
                self.assertNotIn("recipient", reply)
                with self.assertRaises(ValueError):
                    parse_request(json.dumps(self.payload | {"recipient": label}).encode("utf-8"))

    def test_malformed_unicode_is_rejected(self):
        for command in ("\ud800", "\udfff"):
            with self.subTest(command=repr(command)):
                with self.assertRaisesRegex(ValueError, "invalid Unicode text"):
                    parse_request(json.dumps(self.payload | {"command": command}).encode())
        request = parse_request(json.dumps(self.payload).encode())
        with self.assertRaisesRegex(ValueError, "invalid Unicode text"):
            encode_reply(request, "\ud800")

    def test_deep_json_and_invalid_utf8_fail_as_value_error(self):
        # Depending on the Python recursion limit the deep array is rejected
        # during decoding or by the required object-shape check.
        with self.assertRaises(ValueError):
            parse_request(b"[" * 1500 + b"]" * 1500)
        for raw in (b"\xff", b"{}{}"):
            with self.subTest(length=len(raw)):
                with self.assertRaisesRegex(ValueError, "invalid request JSON"):
                    parse_request(raw)
