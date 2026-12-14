import json
import unittest

from autopilot.mobywatel_qwen_profile import DEFAULT_MODEL_ID, classify_profile, classify_capabilities, diagnose_capabilities, diagnose_profile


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

    def capabilities(self):
        return {
            "transport": "LOCAL_ONLY",
            "remoteExecution": False,
            "handoffActions": ["SHOW_MESSAGE", "OPEN_APP"],
            "handoffRequiresUserConfirmation": True,
            "agentProfile": self.profile.copy(),
        }

    def test_complete_static_capabilities_are_compatible(self):
        self.assertEqual(classify_capabilities(json.dumps(self.capabilities()).encode()),
                         "STATIC_SKELETON_COMPATIBLE")

    def test_capability_expansion_and_invalid_nested_profiles_are_rejected(self):
        for changed in (
            {"remoteExecution": True},
            {"remoteExecution": 0},
            {"handoffRequiresUserConfirmation": False},
            {"handoffRequiresUserConfirmation": 1},
            {"handoffActions": ["SHOW_MESSAGE", "OPEN_APP", "OTHER"]},
            {"transport": "REMOTE"},
            {"agentProfile": None},
            {"agentProfile": self.profile | {"inferenceAvailable": True}},
            {"unexpected": True},
        ):
            with self.subTest(changed=changed):
                self.assertEqual(classify_capabilities(json.dumps(self.capabilities() | changed).encode()),
                                 "UNVERIFIED")

    def test_nested_duplicates_and_missing_fields_are_rejected(self):
        raw = json.dumps(self.capabilities()).encode()
        duplicate = raw.replace(b'"inferenceAvailable": false',
                                b'"inferenceAvailable": false, "inferenceAvailable": false')
        self.assertEqual(classify_capabilities(duplicate), "UNVERIFIED")
        for key in self.capabilities():
            cap = self.capabilities()
            del cap[key]
            self.assertEqual(classify_capabilities(json.dumps(cap).encode()), "UNVERIFIED")

    def test_diagnostic_reasons_are_fixed_and_do_not_echo_input(self):
        cases = (
            (b"", "INPUT_LIMIT"),
            (b" " * 4097, "INPUT_LIMIT"),
            (b"\xff", "INVALID_JSON"),
            (b"{}", "INVALID_SHAPE"),
            (json.dumps(self.capabilities() | {"transport": "private fixture"}).encode(),
             "CAPABILITY_MISMATCH"),
            (json.dumps(self.capabilities() | {"agentProfile": None}).encode(),
             "PROFILE_MISMATCH"),
        )
        for raw, reason in cases:
            with self.subTest(reason=reason):
                self.assertEqual(diagnose_capabilities(raw), ("UNVERIFIED", reason))
                self.assertEqual(classify_capabilities(raw), "UNVERIFIED")
        self.assertEqual(diagnose_capabilities(json.dumps(self.capabilities()).encode()),
                         ("STATIC_SKELETON_COMPATIBLE", "STATIC_ONLY"))

    def test_strict_json_rejects_nonfinite_constants_in_both_entry_points(self):
        for value in (b"NaN", b"Infinity", b"-Infinity"):
            with self.subTest(value=value):
                raw = json.dumps(self.capabilities()).encode().replace(
                    b'"remoteExecution": false', b'"remoteExecution": ' + value)
                self.assertEqual(diagnose_capabilities(raw), ("UNVERIFIED", "INVALID_JSON"))
                profile = json.dumps(self.profile).encode().replace(
                    b'"inferenceAvailable": false', b'"inferenceAvailable": ' + value)
                self.assertEqual(classify_profile(profile), "UNVERIFIED")

    def test_size_boundary_is_exact_for_utf8_bytes(self):
        raw = json.dumps(self.capabilities()).encode()
        at_limit = raw + b" " * (4096 - len(raw))
        self.assertEqual(diagnose_capabilities(at_limit),
                         ("STATIC_SKELETON_COMPATIBLE", "STATIC_ONLY"))
        self.assertEqual(diagnose_capabilities(at_limit + b" "),
                         ("UNVERIFIED", "INPUT_LIMIT"))

    def test_profile_diagnostic_reasons_are_fixed_and_classification_is_unchanged(self):
        cases = (
            (b"", ("UNVERIFIED", "INPUT_LIMIT")),
            (b" " * 4097, ("UNVERIFIED", "INPUT_LIMIT")),
            (b"\xff", ("UNVERIFIED", "INVALID_JSON")),
            (b"{}", ("UNVERIFIED", "PROFILE_MISMATCH")),
            (json.dumps(self.profile | {"status": "private fixture"}).encode(),
             ("UNVERIFIED", "PROFILE_MISMATCH")),
            (json.dumps(self.profile).encode(),
             ("STATIC_SKELETON_COMPATIBLE", "STATIC_ONLY")),
        )
        for raw, expected in cases:
            with self.subTest(reason=expected[1]):
                self.assertEqual(diagnose_profile(raw), expected)
                self.assertEqual(classify_profile(raw), expected[0])

    def test_both_entry_points_share_input_and_json_error_classification(self):
        for raw, reason in (
            (None, "INPUT_LIMIT"),
            (bytearray(b"{}"), "INPUT_LIMIT"),
            (b"", "INPUT_LIMIT"),
            (b" " * 4097, "INPUT_LIMIT"),
            (b"\xff", "INVALID_JSON"),
            (b'{"x":1,"x":2}', "INVALID_JSON"),
            (b'{"x":NaN}', "INVALID_JSON"),
            (b"{}{}", "INVALID_JSON"),
        ):
            with self.subTest(reason=reason):
                self.assertEqual(diagnose_profile(raw), ("UNVERIFIED", reason))
                self.assertEqual(diagnose_capabilities(raw), ("UNVERIFIED", reason))

    def test_escaped_lone_surrogates_are_invalid_json_in_both_entry_points(self):
        for raw in (
            rb'{"x":"\uD800"}',
            rb'{"\uDC00":"x"}',
            rb'{"x":["\uD800x"]}',
            rb'{"x":{"y":"\uDC00"}}',
        ):
            with self.subTest(raw=raw):
                self.assertEqual(diagnose_profile(raw), ("UNVERIFIED", "INVALID_JSON"))
                self.assertEqual(diagnose_capabilities(raw), ("UNVERIFIED", "INVALID_JSON"))

    def test_valid_supplementary_unicode_remains_valid_json(self):
        raw = rb'{"x":"\uD83D\uDE00"}'
        self.assertEqual(diagnose_profile(raw), ("UNVERIFIED", "PROFILE_MISMATCH"))
        self.assertEqual(diagnose_capabilities(raw), ("UNVERIFIED", "INVALID_SHAPE"))

    def test_valid_static_profile_is_independent_of_json_whitespace_and_key_order(self):
        for indent in (None, 1, 2):
            for sort_keys in (False, True):
                with self.subTest(indent=indent, sort_keys=sort_keys):
                    profile = json.dumps(self.profile, indent=indent, sort_keys=sort_keys).encode()
                    capabilities = json.dumps(self.capabilities(), indent=indent, sort_keys=sort_keys).encode()
                    self.assertEqual(diagnose_profile(profile),
                                     ("STATIC_SKELETON_COMPATIBLE", "STATIC_ONLY"))
                    self.assertEqual(diagnose_capabilities(capabilities),
                                     ("STATIC_SKELETON_COMPATIBLE", "STATIC_ONLY"))

    def test_valid_json_scalars_do_not_become_static_metadata(self):
        for raw in (b"null", b"false", b"0", b"[]", b'""'):
            with self.subTest(raw=raw):
                self.assertEqual(diagnose_profile(raw), ("UNVERIFIED", "PROFILE_MISMATCH"))
                self.assertEqual(diagnose_capabilities(raw), ("UNVERIFIED", "INVALID_SHAPE"))

    def test_numeric_overflow_is_rejected_consistently(self):
        for value in (b"1e9999", b"-1e9999", b"9.9e999"):
            raw = b'{"x":' + value + b'}'
            with self.subTest(value=value):
                self.assertEqual(diagnose_profile(raw), ("UNVERIFIED", "INVALID_JSON"))
                self.assertEqual(diagnose_capabilities(raw), ("UNVERIFIED", "INVALID_JSON"))

    def test_finite_numeric_values_remain_shape_mismatches(self):
        for raw in (b'{"x":1.5}', b'{"x":-1e3}', b'{"x":0.0}'):
            with self.subTest(raw=raw):
                self.assertEqual(diagnose_profile(raw), ("UNVERIFIED", "PROFILE_MISMATCH"))
                self.assertEqual(diagnose_capabilities(raw), ("UNVERIFIED", "INVALID_SHAPE"))
