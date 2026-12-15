"""Boundary cases for advisory inventory comparison; no filesystem or publication."""
import unittest

from publication.inventory_comparison import compare_inventories

A = "a" * 64
B = "b" * 64


class InventoryComparisonBoundaryTests(unittest.TestCase):
    def test_exact_inventory_count_limit(self):
        full = {f"assets/item-{i:04d}.txt": A for i in range(4096)}
        result = compare_inventories(full, full)
        self.assertTrue(result["identical"])
        self.assertEqual(4096, len(result["matching"]))
        too_many = {**full, "extra.txt": B}
        for left, right in ((full, too_many), (too_many, full)):
            with self.assertRaises(ValueError):
                compare_inventories(left, right)

    def test_exact_path_length_limit(self):
        accepted = {"a" * 1024: A}
        rejected = {"a" * 1025: A}
        self.assertTrue(compare_inventories(accepted, accepted)["identical"])
        for left, right in ((accepted, rejected), (rejected, accepted)):
            with self.assertRaises(ValueError):
                compare_inventories(left, right)

    def test_direction_preserves_symmetric_parts_and_swaps_missing_added(self):
        left = {"same": A, "changed": A, "left-only": B}
        right = {"same": A, "changed": B, "right-only": A}
        forward = compare_inventories(left, right)
        reverse = compare_inventories(right, left)
        self.assertEqual(forward["matching"], reverse["matching"])
        self.assertEqual(forward["changed"], reverse["changed"])
        self.assertEqual(forward["missing"], reverse["added"])
        self.assertEqual(forward["added"], reverse["missing"])
        self.assertEqual(forward["expectedFingerprint"], reverse["observedFingerprint"])
        self.assertEqual(forward["observedFingerprint"], reverse["expectedFingerprint"])


if __name__ == "__main__":
    unittest.main()
