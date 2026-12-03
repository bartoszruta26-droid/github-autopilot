"""Review findings are scoped, evidence-based and stable across reviewers."""
import unittest
from autopilot.review import review_plan
SHA="a"*40
OLD="b"*40
def finding(key="F1",**kw):
    return {"id":key,"head":SHA,"path":"src/a.py","line":10,"severity":"HIGH",
            "category":"CORRECTNESS","summary":"Incorrect boundary condition",
            "evidence":["src/a.py:10 contradicts test fixture"],"confirmed":True,**kw}

class ReviewTests(unittest.TestCase):
    def plan(self, findings,**kw):
        # Explicit synthetic reviewed paths, not an inferred production observation.
        kw.setdefault("reviewed_paths", ["src/a.py"])
        return review_plan(SHA,findings,changed_paths=["src/a.py"],**kw)

    def test_confirmed_critical_prioritized(self):
        p=self.plan([finding("low",severity="LOW",line=20),finding("high"),
                     finding("critical",severity="CRITICAL",line=30)])
        self.assertEqual([x["id"] for x in p["actionable"]],["critical","high","low"])

    def test_stale_finding_not_actionable(self):
        p=self.plan([finding(head=OLD)])
        self.assertEqual(p["actionable"],[])
        self.assertEqual(p["deferred"][0]["reason"],"STALE_HEAD")

    def test_unconfirmed_finding_deferred(self):
        p=self.plan([finding(confirmed=False,evidence=[])])
        self.assertEqual(p["deferred"][0]["reason"],"UNCONFIRMED")

    def test_confirmed_requires_evidence(self):
        with self.assertRaises(ValueError):
            self.plan([finding(evidence=[])])

    def test_outside_changed_paths_deferred(self):
        p=self.plan([finding(path="src/b.py")])
        self.assertEqual(p["deferred"][0]["reason"],"OUTSIDE_SCOPE")

    def test_style_suggestion_not_automatic_fix(self):
        p=self.plan([finding(category="STYLE",severity="LOW")])
        self.assertEqual(p["deferred"][0]["reason"],"STYLE_ONLY")

    def test_duplicate_findings_are_consolidated(self):
        p=self.plan([finding("A"),finding("B",evidence=["second reviewer evidence"])])
        self.assertEqual(len(p["actionable"]),1)
        self.assertEqual(p["actionable"][0]["sourceIds"],["A","B"])
        self.assertEqual(len(p["actionable"][0]["evidence"]),2)

    def test_duplicate_conflicting_severity_uses_highest(self):
        p=self.plan([finding("A",severity="LOW"),finding("B",severity="HIGH")])
        self.assertEqual(p["actionable"][0]["severity"],"HIGH")

    def test_distinct_issues_same_line_not_merged(self):
        p=self.plan([finding("A"),finding("B",summary="Null dereference")])
        self.assertEqual(len(p["actionable"]),2)

    def test_deterministic_order_and_immutable_inputs(self):
        a,b=finding("A"),finding("B",line=20)
        expected=self.plan([a,b])
        self.assertEqual(expected,self.plan([b,a]))
        expected["actionable"][0]["evidence"].append("extra")
        self.assertNotIn("extra",a["evidence"])

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError):
            self.plan([finding("A"),finding("A",line=20)])

    def test_invalid_finding_fields(self):
        for updates in ({"severity":"FAKE"},{"line":True},{"path":"../a.py"},
                        {"category":"FAKE"},{"confirmed":1},{"head":"main"}):
            with self.subTest(updates=updates),self.assertRaises(ValueError):
                self.plan([finding(**updates)])

    def test_no_findings_does_not_prove_review_complete(self):
        p=self.plan([])
        self.assertFalse(p["reviewComplete"])

    def test_review_coverage_requires_explicit_observation(self):
        p=self.plan([],coverage_complete=True)
        self.assertTrue(p["reviewComplete"])
        self.assertFalse(p["hasBlockingFindings"])

    def test_unresolved_high_priority_prevents_clean_review(self):
        p=self.plan([finding(confirmed=False,evidence=[])],coverage_complete=True)
        self.assertTrue(p["hasUnresolvedHigh"])
        self.assertFalse(p["reviewComplete"])

    def test_high_confirmed_blocks_release(self):
        p=self.plan([finding()],coverage_complete=True)
        self.assertTrue(p["hasBlockingFindings"])

    def test_medium_confirmed_actionable_not_high_blocker(self):
        p=self.plan([finding(severity="MEDIUM")],coverage_complete=True)
        self.assertFalse(p["hasBlockingFindings"])
        self.assertEqual(len(p["actionable"]),1)


class ReviewCoverageTests(unittest.TestCase):
    def test_flag_without_paths_cannot_prove_coverage(self):
        p=review_plan(SHA,[],changed_paths=["a.py"],coverage_complete=True)
        self.assertFalse(p["reviewComplete"])
        self.assertEqual(p["missingPaths"],["a.py"])

    def test_partial_review_never_passes(self):
        p=review_plan(SHA,[],changed_paths=["a.py","b.py"],coverage_complete=True,
                      reviewed_paths=["a.py"],base_head=OLD)
        self.assertFalse(p["reviewComplete"])
        self.assertEqual(p["missingPaths"],["b.py"])

    def test_full_review_retains_base_and_coverage(self):
        p=review_plan(SHA,[],changed_paths=["a.py","b.py"],coverage_complete=True,
                      reviewed_paths=["b.py","a.py"],base_head=OLD)
        self.assertTrue(p["reviewComplete"])
        self.assertEqual(p["baseSha"],OLD)
        self.assertEqual(p["missingPaths"],[])

    def test_coverage_paths_are_unique_and_in_scope(self):
        for paths in (["a.py","a.py"],["outside.py"],"a.py"):
            with self.subTest(paths=paths),self.assertRaises(ValueError):
                review_plan(SHA,[],changed_paths=["a.py"],reviewed_paths=paths)


class ReviewIdentityTests(unittest.TestCase):
    def test_duplicate_changed_paths_rejected(self):
        with self.assertRaises(ValueError):
            review_plan(SHA,[],changed_paths=["a.py","a.py"],
                        reviewed_paths=["a.py"],coverage_complete=True,base_head=OLD)

    def test_finding_identity_cannot_contain_control_characters(self):
        for key in ("F\n1","F\t1","F\x7f1"):
            with self.subTest(key=key),self.assertRaises(ValueError):
                review_plan(SHA,[finding(key)],changed_paths=["src/a.py"])

    def test_multiline_evidence_remains_supported(self):
        result=review_plan(SHA,[finding(evidence=["line one\nline two"])],
                           changed_paths=["src/a.py"])
        self.assertEqual(result["actionable"][0]["evidence"],["line one\nline two"])
