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

    def test_blocked_plan_reports_each_omission_in_path_order(self):
        rows = [row("valid.py", 10, required=True), row("optional.py", 1, 99),
                row("unknown.py", None, required=True)]
        for budget, required_reason in ((9, "REQUIRED_BUDGET"), (10, "BLOCKED_REQUIRED")):
            with self.subTest(budget=budget):
                plan = self.plan(rows, budget, required_paths=["missing.py"])
                self.assertEqual(plan, self.plan(rows[::-1], budget, required_paths=["missing.py"]))
                self.assertFalse(plan["ready"])
                self.assertEqual(plan["selected"], [])
                self.assertEqual(plan["usedBytes"], 0)
                self.assertEqual(plan["omitted"], [
                    {"path": "missing.py", "reason": "MISSING_REQUIRED", "required": True},
                    {"path": "optional.py", "reason": "BLOCKED_REQUIRED", "required": False},
                    {"path": "unknown.py", "reason": "UNKNOWN_SIZE", "required": True},
                    {"path": "valid.py", "reason": required_reason, "required": True},
                ])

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


    def test_missing_required_source_cannot_silently_disappear(self):
        p = self.plan([row("optional.py")], required_paths=["required.py"])
        self.assertFalse(p["ready"])
        self.assertEqual(p["selected"], [])
        self.assertIn({"path":"required.py","reason":"MISSING_REQUIRED","required":True},p["omitted"])

    def test_explicit_required_path_overrides_optional_flag(self):
        p = self.plan([row("required.py",15,0),row("optional.py",10,99)],
                      required_paths=["required.py"])
        self.assertEqual([x["path"] for x in p["selected"]], ["required.py"])
        self.assertTrue(p["selected"][0]["required"])

    def test_foreign_repo_metadata_cannot_satisfy_required_source(self):
        p = self.plan([row("a.py",required=True,repository="another/repo")])
        self.assertFalse(p["ready"])
        self.assertEqual(p["omitted"][0]["reason"], "FOREIGN_REPOSITORY")

    def test_explicit_nonregular_source_is_excluded(self):
        for meta in ({"mode":"120000"},{"type":"commit"},{"mode":"160000"}):
            with self.subTest(meta=meta):
                p = self.plan([row("a.py",required=True,**meta)])
                self.assertFalse(p["ready"])
                self.assertEqual(p["omitted"][0]["reason"], "NON_REGULAR_SOURCE")

    def test_invalid_required_path_list_rejected(self):
        for paths in ("a.py", ["../a"], ["a.py","a.py"]):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                self.plan([],required_paths=paths)

    def test_credential_backups_excluded_from_required_context(self):
        p = self.plan([row(".aws/credentials",required=True)])
        self.assertFalse(p["ready"])
        self.assertEqual(p["omitted"][0]["reason"], "EXCLUDED_PATH")

    def test_invalid_metadata_types_and_ranges(self):
        for item in (row("a.py", -1), row("a.py", "10"), row("a.py", priority=101),
                     row("a.py", priority=-1), row("a.py", required="yes"),
                     row("a.py", head="not-a-sha")):
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.plan([item])

    def test_byte_budget_is_not_token_measurement(self):
        p = self.plan([row("a.py", size=7, tokens=999999)], budget=7)
        self.assertTrue(p["ready"])
        self.assertEqual(p["budgetBytes"], 7)
        self.assertEqual(p["usedBytes"], 7)
        self.assertNotIn("tokens", p["selected"][0])
        self.assertFalse(any("token" in key.lower() for key in p))


class ContextAncestorTests(unittest.TestCase):
    def plan(self, rows, **kw):
        return select_context("owner/repo", SHA, rows, budget_bytes=100, **kw)

    def test_same_commit_file_ancestor_is_contradictory(self):
        for ancestor in (row("src"), row("src",type="blob",mode="100644"),
                         row("src",type="blob",mode="120000"),
                         row("src",type="commit",mode="160000"),
                         row("src",type="tree",mode="100644")):
            for rows in ([ancestor,row("src/a.py",required=True)],
                         [row("src/a.py",required=True),ancestor]):
                with self.subTest(ancestor=ancestor,rows=rows), self.assertRaises(ValueError):
                    self.plan(rows)

    def test_deep_descendant_checks_all_observed_ancestors(self):
        with self.assertRaises(ValueError):
            self.plan([row("src",mode="120000"),row("src/deep/a.py")])

    def test_real_tree_or_omitted_ancestor_preserves_partial_context(self):
        for rows in ([row("src/a.py",required=True)],
                     [row("src",type="tree",mode="040000"),row("src/a.py",required=True)]):
            with self.subTest(rows=rows):
                report=self.plan(rows)
                self.assertTrue(report["ready"])
                self.assertEqual([x["path"] for x in report["selected"]],["src/a.py"])

    def test_stale_or_foreign_ancestor_is_not_current_tree_proof(self):
        for ancestor in (row("src",head="c"*40),row("src",repository="other/repo")):
            with self.subTest(ancestor=ancestor):
                report=self.plan([ancestor,row("src/a.py",required=True)])
                self.assertTrue(report["ready"])
                self.assertEqual([x["path"] for x in report["selected"]],["src/a.py"])

    def test_large_interleaved_context_retains_required_first_and_exact_budget(self):
        rows = [row(f"src/{i:04d}.py", size=i % 7, priority=i % 101,
                    required=i % 5 == 0) for i in range(1000)]
        required = sorted((x for x in rows if x["required"]),
                          key=lambda x: (-x["priority"], x["size"], x["path"]))
        optional = sorted((x for x in rows if not x["required"]),
                          key=lambda x: (-x["priority"], x["size"], x["path"]))
        required_bytes = sum(x["size"] for x in required)
        for budget in (required_bytes - 1, required_bytes, required_bytes + 100):
            with self.subTest(budget=budget):
                result = select_context("owner/repo", SHA, rows, budget_bytes=budget)
                if budget < required_bytes:
                    self.assertFalse(result["ready"])
                    self.assertEqual(result["selected"], [])
                    continue
                chosen, used = [], 0
                for item in required + optional:
                    if used + item["size"] <= budget:
                        chosen.append(item["path"])
                        used += item["size"]
                self.assertEqual([x["path"] for x in result["selected"]], chosen)
                self.assertEqual(result["usedBytes"], used)
                self.assertTrue(result["ready"])
                self.assertEqual(result, select_context(
                    "owner/repo", SHA, rows[::-1], budget_bytes=budget))
