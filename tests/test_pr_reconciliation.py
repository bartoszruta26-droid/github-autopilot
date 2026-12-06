"""Advisory historical PR reconciliation; synthetic immutable tree fixtures."""
import unittest
from copy import deepcopy


def blob(path, digest, mode="100644", kind="blob"):
    return {"path":path,"sha":digest*40,"mode":mode,"type":kind}


def snapshot(commit,tree,entries,**kw):
    return {"repository":"Owner/Repo","commitSha":commit*40,"treeSha":tree*40,
            "truncated":False,"entries":entries,**kw}


class PRReconciliationTests(unittest.TestCase):
    def classify(self, base, candidate, main, **kw):
        from autopilot.pr_reconciliation import classify_changes
        return classify_changes(base,candidate,main,**{"authorized":True,**kw})

    def test_exact_three_way_classification_retains_mode_and_sha(self):
        base=snapshot("a","d",[blob("same","1"),blob("unique","1"),
                                blob("conflict","1"),blob("unchanged","1")])
        candidate=snapshot("b","e",[blob("same","2"),blob("unique","2","100755"),
                        blob("conflict","2"),blob("unchanged","1"),blob("new","3")])
        main=snapshot("c","f",[blob("same","2"),blob("unique","1"),
                        blob("conflict","3"),blob("unchanged","4"),blob("main-only","4")])
        before=deepcopy((base,candidate,main))
        report=self.classify(base,candidate,main)
        self.assertEqual({r["path"]:r["state"] for r in report["changes"]},
                         {"same":"ALREADY_INTEGRATED","unique":"UNIQUE",
                          "new":"UNIQUE","conflict":"CONFLICT"})
        self.assertEqual(report["baseCommit"],base["commitSha"])
        self.assertEqual(report["candidateTree"],candidate["treeSha"])
        self.assertEqual(report["mainCommit"],main["commitSha"])
        self.assertFalse(report["mergeAuthorized"])
        self.assertFalse(report["semanticEquivalenceVerified"])
        self.assertEqual((base,candidate,main),before)

    def test_deletion_nonregular_and_hierarchy_collision_require_review(self):
        base=snapshot("a","d",[blob("delete","1"),blob("removed","2")])
        candidate=snapshot("b","e",[blob("folder/item","3"),
                         blob("link","4","120000"),blob("tree","5")])
        main=snapshot("c","f",[blob("delete","1"),blob("folder","6"),
                                blob("tree/item","7")])
        rows={r["path"]:r["state"] for r in self.classify(base,candidate,main)["changes"]}
        self.assertEqual(rows,{"delete":"REVIEW_DELETE","removed":"ALREADY_INTEGRATED",
                         "folder/item":"CONFLICT","link":"REVIEW_NONREGULAR","tree":"CONFLICT"})

    def test_incomplete_or_inconsistent_tree_never_produces_classification(self):
        base=snapshot("a","d",[blob("x","1")])
        candidate=snapshot("b","e",[blob("x","2")])
        main=snapshot("c","f",[blob("x","1")])
        for bad in ({**candidate,"truncated":True},
                    {**candidate,"repository":"other/repo"},
                    {**candidate,"entries":candidate["entries"]*2},
                    {**candidate,"entries":[blob("x","1"),blob("x/y","2")]},
                    {**candidate,"treeSha":base["treeSha"]},
                    {**candidate,"commitSha":base["commitSha"]}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                self.classify(base,bad,main)
        with self.assertRaises(PermissionError):
            self.classify(base,candidate,main,authorized=False)

    def test_sensitive_paths_not_proposed_as_unique(self):
        base=snapshot("a","d",[])
        candidate=snapshot("b","e",[blob(".env","1"),blob("src/a.py","2")])
        main=snapshot("c","f",[])
        rows={r["path"]:r["state"] for r in self.classify(base,candidate,main)["changes"]}
        self.assertEqual(rows,{".env":"REVIEW_PROTECTED","src/a.py":"UNIQUE"})
