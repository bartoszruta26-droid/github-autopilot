import json
import unittest

from autopilot.mobywatel_ui_handoff import prepare_ui_handoff, read_display_result


class MobywatelUiHandoffTest(unittest.TestCase):
    def test_prepare_message_only(self):
        prepared = prepare_ui_handoff("SHOW_MESSAGE", "Przykładowy komunikat")
        data = json.loads(prepared.payload)
        self.assertEqual(prepared.status, "HANDOFF_READY")
        self.assertEqual(data["requestId"], prepared.request_id)
        self.assertEqual(data["message"], "Przykładowy komunikat")
        self.assertEqual(data["kind"], "assistant.android.command")

    def test_open_app_has_no_message(self):
        data = json.loads(prepare_ui_handoff("OPEN_APP").payload)
        self.assertNotIn("message", data)
        self.assertEqual(data["action"], "OPEN_APP")

    def test_reject_unlisted_actions_and_bad_payloads(self):
        for action, message in (("EXECUTE", None), ("READ_MAIL", None),
                                ("OPEN_APP", "extra"), ("SHOW_MESSAGE", ""),
                                ("SHOW_MESSAGE", "😀" * 501),
                                ("SHOW_MESSAGE", "x\x00y")):
            with self.subTest(action=action):
                with self.assertRaises(ValueError):
                    prepare_ui_handoff(action, message)

    def test_result_is_only_correlated(self):
        prepared = prepare_ui_handoff("SHOW_MESSAGE", "fixture")
        result = {"schemaVersion": 1, "kind": "assistant.android.result",
                  "requestId": prepared.request_id, "action": prepared.action,
                  "status": "MESSAGE_DISPLAYED_LOCAL_UNVERIFIED"}
        self.assertEqual(read_display_result(json.dumps(result).encode(), prepared),
                         "CORRELATED_UNVERIFIED")
        for change in ({"requestId": "different"}, {"status": "DONE"},
                       {"schemaVersion": True}, {"extra": "field"}):
            with self.assertRaises(ValueError):
                read_display_result(json.dumps(result | change).encode(), prepared)

    def test_representation_excludes_message(self):
        prepared = prepare_ui_handoff("SHOW_MESSAGE", "synthetic-private-message")
        self.assertNotIn("synthetic-private-message", repr(prepared))

    def test_rejects_duplicate_fields_and_mismatched_action(self):
        prepared = prepare_ui_handoff("SHOW_MESSAGE", "fixture")
        result = {"schemaVersion": 1, "kind": "assistant.android.result",
                  "requestId": prepared.request_id, "action": prepared.action,
                  "status": "MESSAGE_DISPLAYED_LOCAL_UNVERIFIED"}
        raw = json.dumps(result).encode()
        duplicate = raw[:-1] + b', "status":"MESSAGE_DISPLAYED_LOCAL_UNVERIFIED"}'
        for candidate in (duplicate, raw+b"{}", b" " * 4097,
                          json.dumps(result | {"action": "OPEN_APP"}).encode()):
            with self.assertRaises(ValueError):
                read_display_result(candidate, prepared)

    def test_message_utf16_boundary_and_unique_correlation(self):
        a = prepare_ui_handoff("SHOW_MESSAGE", "😀" * 500)
        b = prepare_ui_handoff("SHOW_MESSAGE", "😀" * 500)
        self.assertNotEqual(a.request_id, b.request_id)
        self.assertLessEqual(len(a.payload), 4096)
        with self.assertRaises(ValueError):
            prepare_ui_handoff("SHOW_MESSAGE", "😀" * 501)
