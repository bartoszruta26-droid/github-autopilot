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


class ActualGitTreeReconciliationTests(unittest.TestCase):
    def test_divergent_real_git_trees_and_no_repository_mutation(self):
        import os
        from pathlib import Path
        import subprocess
        import tempfile
        from autopilot.pr_reconciliation import classify_changes
        env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            def git(*args):
                return subprocess.run(["git",*args],cwd=root,env=env,check=True,
                    capture_output=True,timeout=15).stdout
            def commit(label):
                git("add","-A")
                git("commit","-qm",label)
                return git("rev-parse","HEAD").decode().strip()
            def write(path,data):
                target=root/path
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_text(data,encoding="utf-8")
            def tree(commit_sha):
                entries=[]
                raw=git("ls-tree","-r","-t","-z",commit_sha)
                for record in raw.split(b"\x00"):
                    if not record:
                        continue
                    meta,path=record.split(b"\t",1)
                    mode,kind,sha=meta.decode("ascii").split()
                    entries.append({"path":path.decode("utf-8"),"mode":mode,
                                    "type":kind,"sha":sha})
                return {"repository":"fixture/recovery","commitSha":commit_sha,
                        "treeSha":git("rev-parse",commit_sha+"^{tree}").decode().strip(),
                        "truncated":False,"entries":entries}
            git("init","-q")
            git("config","user.name","Synthetic fixture")
            git("config","user.email","fixture@example.invalid")
            git("config","commit.gpgsign","false")
            for path in ("same","conflict","delete"):
                write(path,"base")
            base=commit("base")
            git("checkout","-qb","candidate")
            write("same","shared")
            write("conflict","candidate")
            write("nested/item.py","unique")
            (root/"delete").unlink()
            candidate=commit("candidate")
            git("checkout","-qb","reviewed",base)
            write("same","shared")
            write("conflict","main")
            write("main-only","retained")
            main=commit("main")
            before=git("status","--porcelain")
            report=classify_changes(tree(base),tree(candidate),tree(main),authorized=True)
            self.assertEqual({row["path"]:row["state"] for row in report["changes"]},
                {"same":"ALREADY_INTEGRATED","conflict":"CONFLICT",
                 "nested/item.py":"UNIQUE","delete":"REVIEW_DELETE"})
            self.assertEqual(report["mainTree"],tree(main)["treeSha"])
            self.assertEqual(git("rev-parse","HEAD").decode().strip(),main)
            self.assertEqual(git("status","--porcelain"),before)
            self.assertFalse(report["mergeAuthorized"])
