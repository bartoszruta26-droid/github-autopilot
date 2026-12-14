import json
import unittest

from autopilot.mobywatel_qwen_profile import DEFAULT_MODEL_ID, classify_profile


class MobywatelQwenProfileTest(unittest.TestCase):
    def setUp(self):
        self.profile = {
            "defaultModelId": DEFAULT_MODEL_ID,
            "status": "SKELETON_ONLY",
            "inferenceAvailable": False,
            "autonomousExecutionAvailable": False,
        }

    def classify(self, changes=None):
        return classify_profile(json.dumps(self.profile | (changes or {})).encode("utf-8"))

    def test_static_compatibility_is_not_live_readiness(self):
        self.assertEqual(self.classify(), "STATIC_SKELETON_COMPATIBLE")

    def test_runtime_claims_and_unknown_models_are_unverified(self):
        for changes in (
            {"inferenceAvailable": True},
            {"autonomousExecutionAvailable": True},
            {"status": "READY"},
            {"defaultModelId": "unknown"},
            {"endpoint": "fixture"},
            {"inferenceAvailable": 0},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(self.classify(changes), "UNVERIFIED")

    def test_missing_fields_are_unverified(self):
        for key in self.profile:
            copy = dict(self.profile)
            del copy[key]
            self.assertEqual(classify_profile(json.dumps(copy).encode()), "UNVERIFIED")

    def test_duplicate_keys_and_invalid_messages_are_unverified(self):
        raw = json.dumps(self.profile).encode()
        duplicate = raw[:-1] + b', "status":"SKELETON_ONLY"}'
        for candidate in (duplicate, raw+b"{}", b"\xff", b" " * 4097, b"", [], b"[]"):
            self.assertEqual(classify_profile(candidate), "UNVERIFIED")
