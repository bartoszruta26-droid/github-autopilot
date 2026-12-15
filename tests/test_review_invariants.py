"""Additional deterministic review invariants; synthetic evidence only."""
import copy
import itertools
import unittest

from autopilot.review import review_plan

SHA = "a" * 40
OLD = "b" * 40


def finding(key, **overrides):
    return dict(id=key, head=SHA, path="a.py", line=10, severity="MEDIUM",
                category="CORRECTNESS", summary="Invalid result",
                evidence=["fixture"], confirmed=True) | overrides


class ReviewInvariants(unittest.TestCase):
    def plan(self, findings, **kwargs):
        return review_plan(SHA, findings, **(dict(changed_paths=["a.py", "b.py"],
            reviewed_paths=["a.py", "b.py"], coverage_complete=True,
            base_head=OLD) | kwargs))

    def test_all_permutations_preserve_complete_result(self):
        rows = [finding("c", severity="HIGH", evidence=["c"]),
                finding("a", evidence=["a"]),
                finding("b", path="b.py", line=3),
                finding("d", head=OLD, severity="LOW")]
        expected = self.plan(rows)
        for order in itertools.permutations(rows):
            with self.subTest(order=[x["id"] for x in order]):
                self.assertEqual(self.plan(order), expected)

    def test_normalization_casefold_and_unicode_whitespace(self):
        rows = [finding("a", summary="Straße  mismatch"),
                finding("b", summary="STRASSE\tmismatch")]
        self.assertEqual(self.plan(rows)["actionable"][0]["sourceIds"], ["a", "b"])

    def test_same_summary_different_categories_remain_distinct(self):
        rows = [finding("a"), finding("b", category="RELIABILITY")]
        self.assertEqual(len(self.plan(rows)["actionable"]), 2)

    def test_same_summary_different_paths_remain_distinct(self):
        self.assertEqual(len(self.plan([finding("a"), finding("b", path="b.py")])
                             ["actionable"]), 2)

    def test_unknown_line_does_not_merge_with_concrete_line(self):
        self.assertEqual(len(self.plan([finding("a", line=None), finding("b")])
                             ["actionable"]), 2)

    def test_evidence_union_is_unique_and_sorted(self):
        rows = [finding("a", evidence=["z", "z"]), finding("b", evidence=["a", "z"])]
        self.assertEqual(self.plan(rows)["actionable"][0]["evidence"], ["a", "z"])

    def test_deferred_evidence_cannot_promote_confirmed_severity(self):
        rows = [finding("a", severity="LOW"),
                finding("b", severity="HIGH", confirmed=False, evidence=[])]
        result = self.plan(rows)
        self.assertEqual(result["actionable"][0]["severity"], "LOW")
        self.assertTrue(result["hasUnresolvedHigh"])
        self.assertFalse(result["reviewComplete"])

    def test_duplicate_identity_rejected_even_for_stale_finding(self):
        with self.assertRaises(ValueError):
            self.plan([finding("a"), finding("a", head=OLD)])

    def test_complete_coverage_false_without_observed_flag(self):
        result = self.plan([], coverage_complete=False)
        self.assertEqual(result["missingPaths"], [])
        self.assertFalse(result["reviewComplete"])

    def test_nested_inputs_unchanged_after_result_mutation(self):
        rows = [finding("a"), finding("b", evidence=["other"])]
        snapshot = copy.deepcopy(rows)
        result = self.plan(rows)
        result["actionable"][0]["evidence"].append("new")
        result["actionable"][0]["sourceIds"].clear()
        self.assertEqual(rows, snapshot)
