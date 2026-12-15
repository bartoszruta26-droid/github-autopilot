"""Manifest parity preserves JSON value types, not Python coercion."""
import json
import unittest

from publication.prepare_private import _manifest_pair


def manifests(left, right):
    common = {"name": "example", "version": "0.38.0"}
    return {
        "plugin.json": json.dumps({
            **common, "extensions": {"com.openai": {"interface": left}}
        }).encode("utf-8"),
        ".codex-plugin/plugin.json": json.dumps({
            **common, "interface": right
        }).encode("utf-8"),
    }


class PrivateManifestTypeParityTests(unittest.TestCase):
    def test_json_booleans_cannot_equal_numbers(self):
        for left, right in ((True, 1), (False, 0), (1, True), (0, False)):
            with self.subTest(left=left, right=right):
                a = {"capabilities": [{"enabled": left}]}
                b = {"capabilities": [{"enabled": right}]}
                with self.assertRaisesRegex(ValueError, "mismatched manifest identity"):
                    _manifest_pair(manifests(a, b))

    def test_object_order_does_not_change_manifest_identity(self):
        a = {"displayName": "Example", "capabilities": [{"enabled": True, "count": 1}]}
        b = {"capabilities": [{"count": 1, "enabled": True}], "displayName": "Example"}
        primary, compat = _manifest_pair(manifests(a, b))
        self.assertEqual(primary["name"], compat["name"])

    def test_array_order_remains_significant(self):
        a = {"defaultPrompt": ["First", "Second"]}
        b = {"defaultPrompt": ["Second", "First"]}
        with self.assertRaises(ValueError):
            _manifest_pair(manifests(a, b))


if __name__ == "__main__":
    unittest.main()
