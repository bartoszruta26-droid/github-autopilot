"""Encoding compatibility tests for static metadata, without runtime access."""
import json
import unittest

from autopilot.mobywatel_qwen_profile import (
    DEFAULT_MODEL_ID, diagnose_capabilities, diagnose_profile,
)


class QwenMetadataEncodingTest(unittest.TestCase):
    def setUp(self):
        self.profile = {
            "defaultModelId": DEFAULT_MODEL_ID,
            "status": "SKELETON_ONLY",
            "inferenceAvailable": False,
            "autonomousExecutionAvailable": False,
        }
        self.capabilities = {
            "transport": "LOCAL_ONLY",
            "remoteExecution": False,
            "handoffActions": ["SHOW_MESSAGE", "OPEN_APP"],
            "handoffRequiresUserConfirmation": True,
            "agentProfile": self.profile,
        }

    def test_escaped_equivalent_keys_remain_compatible(self):
        for value, diagnose in ((self.profile, diagnose_profile),
                                (self.capabilities, diagnose_capabilities)):
            raw = json.dumps(value).encode("utf-8").replace(
                b'"defaultModelId"', rb'"\u0064efaultModelId"')
            self.assertEqual(diagnose(raw), ("STATIC_SKELETON_COMPATIBLE", "STATIC_ONLY"))

    def test_escaped_duplicate_keys_are_rejected_after_decoding(self):
        raw = rb'{"status": "x", "\u0073tatus": "x"}'
        for diagnose in (diagnose_profile, diagnose_capabilities):
            self.assertEqual(diagnose(raw), ("UNVERIFIED", "INVALID_JSON"))

    def test_bom_and_non_json_whitespace_are_rejected(self):
        for value, diagnose in ((self.profile, diagnose_profile),
                                (self.capabilities, diagnose_capabilities)):
            raw = json.dumps(value).encode("utf-8")
            for malformed in (b"\xef\xbb\xbf" + raw, raw + b"\xc2\xa0"):
                with self.subTest(malformed=malformed[-8:]):
                    self.assertEqual(diagnose(malformed), ("UNVERIFIED", "INVALID_JSON"))

    def test_size_limit_counts_utf8_bytes_not_unicode_characters(self):
        prefix, suffix = b'{"x":"', b'"}'
        raw = prefix + ("ą" * 2044).encode("utf-8") + suffix
        self.assertEqual(len(raw), 4096)
        self.assertEqual(diagnose_profile(raw), ("UNVERIFIED", "PROFILE_MISMATCH"))
        self.assertEqual(diagnose_capabilities(raw), ("UNVERIFIED", "INVALID_SHAPE"))
        for diagnose in (diagnose_profile, diagnose_capabilities):
            self.assertEqual(diagnose(raw + b" "), ("UNVERIFIED", "INPUT_LIMIT"))
