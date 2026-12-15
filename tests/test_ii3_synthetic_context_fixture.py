"""Tests for explicitly synthetic context-source fixture generation."""
import unittest
from autopilot.context import select_context
from autopilot.synthetic_context_fixture import synthetic_context_fixture

HEAD = "a" * 40


def build(**kw):
    return synthetic_context_fixture("owner/repo", HEAD, **kw)


class ContextFixtureTests(unittest.TestCase):
    def test_seed_and_input_produce_repeatable_rows(self):
        self.assertEqual(build(count=35, required_count=3, seed=17),
                         build(count=35, required_count=3, seed=17))

    def test_different_seed_changes_identifiers(self):
        first, second = build(count=2, seed=0, required_count=0), build(
            count=2, seed=1, required_count=0)
        self.assertNotEqual(first["entries"][0]["blobSha"],
                            second["entries"][0]["blobSha"])

    def test_records_are_marked_unverified_synthetic(self):
        result = build(count=1, required_count=0)
        self.assertEqual(result["observation"], "SYNTHETIC")
        self.assertIs(result["verifiedGitBlobs"], False)
        self.assertIsNone(result["hostSpeedup"])
        self.assertNotIn("content", result["entries"][0])

    def test_unique_metadata_and_bounded_ranges(self):
        result = build(count=257, required_count=7)
        rows = result["entries"]
        self.assertEqual(len(set(x["path"] for x in rows)), 257)
        self.assertTrue(all(1 <= x["size"] <= 4096 for x in rows))
        self.assertTrue(all(0 <= x["priority"] <= 100 for x in rows))
        self.assertEqual(sum(x["required"] for x in rows), 7)

    def test_regular_blob_metadata(self):
        rows = build(count=2, required_count=0)["entries"]
        self.assertTrue(all(x["type"] == "blob" and x["mode"] == "100644"
                            and x["head"] == HEAD for x in rows))
        self.assertTrue(all(len(x["blobSha"]) == 40 for x in rows))

    def test_context_selector_accepts_fixture_without_host_claim(self):
        fixture = build(count=15, required_count=3, seed=1)
        plan = select_context("owner/repo", HEAD, fixture["entries"],
                              budget_bytes=8000, scope=["synthetic/context"])
        self.assertTrue(plan["ready"])
        self.assertLessEqual(plan["usedBytes"], 8000)

    def test_context_selection_is_stable_when_fixture_order_reverses(self):
        fixture = build(count=200, required_count=2, seed=7)
        a = select_context("owner/repo", HEAD, fixture["entries"],
                           budget_bytes=15000)
        b = select_context("owner/repo", HEAD, fixture["entries"][::-1],
                           budget_bytes=15000)
        self.assertEqual(a, b)

    def test_zero_count_is_explicitly_empty(self):
        fixture = build(count=0, required_count=0)
        self.assertEqual(fixture["entries"], ())
        self.assertEqual(fixture["requiredCount"], 0)

    def test_unbounded_or_boolean_parameters_fail(self):
        for opts in ({"count": -1}, {"count": 4097}, {"count": True},
                     {"required_count": 257}, {"required_count": -1},
                     {"required_count": False}, {"seed": -1},
                     {"seed": 2**32}, {"seed": 1.5}):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                build(**opts)

    def test_invalid_full_source_head_is_rejected(self):
        with self.assertRaises(ValueError):
            synthetic_context_fixture("owner/repo", "not-a-full-sha")


if __name__ == "__main__":
    unittest.main()
