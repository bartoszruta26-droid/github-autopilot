"""Exercise package inventory comparisons without any release or transport."""
import unittest

from publication.inventory_comparison import compare_inventories

A = "a" * 64
B = "b" * 64


class InventoryComparisonTests(unittest.TestCase):
    def test_exact_content_independent_of_order(self):
        expected = {"plugin.json": A, "skills/a/SKILL.md": B}
        result = compare_inventories(expected, dict(reversed(list(expected.items()))))
        self.assertTrue(result["identical"])
        self.assertEqual(["plugin.json", "skills/a/SKILL.md"], result["matching"])
        self.assertEqual("SUPPLIED_INVENTORIES_ONLY", result["scope"])

    def test_distinguishes_changed_missing_and_added(self):
        expected = {"plugin.json": A, "skills/a/SKILL.md": B, "assets/logo.svg": A}
        observed = {"plugin.json": B, "assets/logo.svg": A, "skills/b/SKILL.md": B}
        result = compare_inventories(expected, observed)
        self.assertFalse(result["identical"])
        self.assertEqual(["assets/logo.svg"], result["matching"])
        self.assertEqual(["plugin.json"], result["changed"])
        self.assertEqual(["skills/a/SKILL.md"], result["missing"])
        self.assertEqual(["skills/b/SKILL.md"], result["added"])

    def test_rejects_empty_or_invalid_inventories(self):
        for invalid in ({}, {"a": "x"}, {"a": A.upper()}, {"a": None}, [],
                        {"../outside": A}, {"/absolute": A}, {"a//b": A},
                        {"a\\b": A}, {"a\u0000b": A}):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    compare_inventories({"plugin.json": A}, invalid)

    def test_does_not_modify_supplied_inventories(self):
        before = {"a": A}
        after = {"a": B}
        compare_inventories(before, after)
        self.assertEqual({"a": A}, before)
        self.assertEqual({"a": B}, after)

    def test_inventory_fingerprints_are_order_independent_and_content_sensitive(self):
        expected = {"plugin.json": A, "skills/żółć/SKILL.md": B}
        reversed_order = dict(reversed(list(expected.items())))
        equal = compare_inventories(expected, reversed_order)
        self.assertEqual("SORTED_ASCII_JSON_V1", equal["fingerprintFormat"])
        self.assertRegex(equal["expectedFingerprint"], r"^[0-9a-f]{64}$")
        self.assertEqual(equal["expectedFingerprint"], equal["observedFingerprint"])
        for changed in ({"plugin.json": B, "skills/żółć/SKILL.md": B},
                        {"plugin.json": A, "skills/żółć/SKILL.md": B, "extra.md": A},
                        {"plugin.json": A}):
            with self.subTest(changed=changed):
                result = compare_inventories(expected, changed)
                self.assertEqual(equal["expectedFingerprint"], result["expectedFingerprint"])
                self.assertNotEqual(result["expectedFingerprint"], result["observedFingerprint"])


if __name__ == "__main__":
    unittest.main()
