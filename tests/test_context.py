"""Context selection preserves verified provenance and hard budgets."""
import unittest
from autopilot.context import select_context
SHA = "a" * 40
BLOB = "b" * 40

def row(path, size=10, priority=1, required=False, head=SHA, **kw):
    return dict(path=path, blobSha=BLOB, head=head, size=size,
                priority=priority, required=required, **kw)

class ContextTests(unittest.TestCase):
    def plan(self, rows, budget=20, **kw):
        return select_context("owner/repo", SHA, rows, budget_bytes=budget, **kw)

    def test_required_precedes_optional(self):
        p = self.plan([row("a.py", 10, 99), row("b.py", 15, 0, True)])
        self.assertEqual([x["path"] for x in p["selected"]], ["b.py"])
        self.assertEqual(p["usedBytes"], 15)

    def test_required_over_budget_blocks_without_partial_selection(self):
        p = self.plan([row("a.py", 15, required=True), row("b.py", 10, required=True)])
        self.assertFalse(p["ready"])
        self.assertEqual(p["selected"], [])
        self.assertEqual(p["usedBytes"], 0)

    def test_unknown_required_size_blocks(self):
        self.assertFalse(self.plan([row("a.py", None, required=True)])["ready"])

    def test_unknown_optional_size_is_not_zero(self):
        p = self.plan([row("a.py", None), row("b.py", 5)])
        self.assertEqual([x["path"] for x in p["selected"]], ["b.py"])
        self.assertEqual(p["omitted"][0]["reason"], "UNKNOWN_SIZE")

    def test_stale_required_head_blocks(self):
        p = self.plan([row("a.py", head="c"*40, required=True)])
        self.assertFalse(p["ready"])
        self.assertEqual(p["omitted"][0]["reason"], "STALE_HEAD")

    def test_stable_priority_size_path(self):
        rows = [row("z.py", 5, 2), row("b.py", 5, 2), row("a.py", 6, 2)]
        a = self.plan(rows, 10)
        self.assertEqual(a, self.plan(list(reversed(rows)), 10))
        self.assertEqual([x["path"] for x in a["selected"]], ["b.py", "z.py"])

    def test_skip_large_optional_to_fit_smaller(self):
        p = self.plan([row("a.py", 100, 9), row("b.py", 5, 1)])
        self.assertEqual([x["path"] for x in p["selected"]], ["b.py"])

    def test_scope_and_secret_exclusion(self):
        p = self.plan([row("src/a.py"), row("src2/b.py"), row("src/.env")], scope=["src"])
        self.assertEqual([x["path"] for x in p["selected"]], ["src/a.py"])

    def test_required_secret_blocks(self):
        p = self.plan([row(".env", required=True)])
        self.assertFalse(p["ready"])

    def test_reject_invalid_entries(self):
        for rows in ([row("../a")], [row("a"), row("a")], [row("a", True)],
                     [row("a", priority=True)], [row("a", required=1)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.plan(rows)
        with self.assertRaises(ValueError):
            self.plan([], True)

    def test_metadata_only_no_untrusted_content(self):
        p = self.plan([row("a.py", content="secret")])
        self.assertNotIn("content", p["selected"][0])
        self.assertEqual(p["selected"][0]["blobSha"], BLOB)

    def test_zero_budget_and_empty_queue(self):
        p = self.plan([], 0)
        self.assertTrue(p["ready"])
        self.assertEqual(p["usedBytes"], 0)
