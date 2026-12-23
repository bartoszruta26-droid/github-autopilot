"""II-3 synthetic context-selection boundary matrix; metadata only."""
import unittest
from autopilot.context import select_context

HEAD = "a" * 40
BLOB = "b" * 40


def entry(path, *, size=1, priority=1, required=False, head=HEAD, **other):
    return dict(path=path, head=head, blobSha=BLOB, size=size,
                priority=priority, required=required, **other)


def select(rows, *, budget=20, **options):
    return select_context("owner/repo", HEAD, rows, budget_bytes=budget, **options)


class ContextBoundaryMatrix(unittest.TestCase):
    def test_large_permutation_stability(self):
        rows = [entry(f"docs/{i:04d}.md", size=(i % 7) + 1,
                      priority=i % 5) for i in range(300)]
        first = select(rows, budget=150)
        self.assertEqual(first, select(rows[::-1], budget=150))
        self.assertLessEqual(first["usedBytes"], 150)

    def test_required_exact_fit_and_optional_omission(self):
        result = select([entry("required.md", size=9, required=True),
                         entry("optional.md", size=1, priority=100)], budget=9)
        self.assertEqual([x["path"] for x in result["selected"]], ["required.md"])
        self.assertTrue(result["ready"])

    def test_required_overflow_never_returns_partial_selection(self):
        rows = [entry("required1.md", size=7, required=True),
                entry("required2.md", size=7, required=True)]
        result = select(rows, budget=13)
        self.assertFalse(result["ready"])
        self.assertEqual(result["selected"], [])
        self.assertEqual(result["usedBytes"], 0)

    def test_required_unknown_size_does_not_count_as_zero(self):
        result = select([entry("unknown.md", size=None, required=True)], budget=0)
        self.assertFalse(result["ready"])
        self.assertIn("UNKNOWN_SIZE", [x["reason"] for x in result["omitted"]])

    def test_stale_optional_entry_does_not_block_required(self):
        rows = [entry("fresh.md", required=True),
                entry("old.md", head="c"*40)]
        result = select(rows)
        self.assertTrue(result["ready"])
        self.assertEqual([x["path"] for x in result["selected"]], ["fresh.md"])
        self.assertIn("STALE_HEAD", [x["reason"] for x in result["omitted"]])

    def test_zero_sized_metadata_is_deterministic(self):
        rows = [entry("a.md", size=0, priority=2),
                entry("b.md", size=0, priority=1)]
        result = select(rows, budget=0)
        self.assertEqual([x["path"] for x in result["selected"]], ["a.md", "b.md"])
        self.assertEqual(result["usedBytes"], 0)

    def test_scope_is_component_aware(self):
        rows = [entry("src/a.py"), entry("src2/b.py")]
        result = select(rows, scope=["src"])
        self.assertEqual([x["path"] for x in result["selected"]], ["src/a.py"])

    def test_required_missing_is_not_silently_removed(self):
        result = select([entry("present.md")], required_paths=["missing.md"])
        self.assertFalse(result["ready"])
        self.assertIn("MISSING_REQUIRED", [x["reason"] for x in result["omitted"]])

    def test_duplicate_path_fails_closed(self):
        rows = [entry("same.md"), entry("same.md")]
        with self.assertRaises(ValueError):
            select(rows)

    def test_invalid_budget_types_fail_closed(self):
        for budget in (True, 1.5, "12", -1):
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                select([], budget=budget)


if __name__ == "__main__":
    unittest.main()
