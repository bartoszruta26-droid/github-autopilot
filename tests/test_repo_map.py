"""Repository map tests: metadata only, deterministic, bounded and scoped."""
import unittest
from autopilot.repo_map import build_map

SHA = "a" * 40
def item(path, size=1, mode="100644", kind="blob"):
    return {"path": path, "type": kind, "mode": mode, "size": size, "sha": SHA}

class RepositoryMapTests(unittest.TestCase):
    def make(self, entries, **kw):
        return build_map("owner/repo", SHA, entries, **kw)

    def test_metadata_only_and_deterministic(self):
        items = [item("src/b.py"), item("src/a.py")]
        a = self.make(items)
        self.assertEqual(a, self.make(list(reversed(items))))
        self.assertEqual([x["path"] for x in a["files"]], ["src/a.py", "src/b.py"])
        self.assertEqual(a["head"], SHA)
        self.assertNotIn("content", a["files"][0])

    def test_focus_and_priority_with_budget(self):
        a = self.make([item("README.md"), item("src/audio.py"), item("src/z.py")],
                      focus=["audio"], max_files=1)
        self.assertEqual([x["path"] for x in a["files"]], ["src/audio.py"])
        self.assertEqual(a["omittedByBudget"], 2)

    def test_secrets_and_generated_paths_excluded(self):
        a = self.make([item(".env"), item("config/.env.prod"), item("keys/id_rsa"),
                       item("cert.pem"), item("node_modules/x.js"), item("build/out.py"),
                       item("src/main.py"), item("credentials.json")])
        self.assertEqual([x["path"] for x in a["files"]], ["src/main.py"])
        self.assertEqual(a["excluded"], 7)

    def test_symlinks_submodules_and_trees_not_followed(self):
        a = self.make([item("link", mode="120000"), item("vendor", mode="160000", kind="commit"),
                       item("src", mode="040000", kind="tree"), item("src/a.py")])
        self.assertEqual(len(a["files"]), 1)

    def test_reject_duplicate_and_unsafe_paths(self):
        for entries in ([item("a"), item("a")], [item("../a")], [item("/a")],
                        [item("a//b")], [item("a\\b")], [item("a/./b")]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                self.make(entries)

    def test_partial_tree_is_not_complete(self):
        a = self.make([item("a.py")], truncated=True)
        self.assertFalse(a["treeComplete"])

    def test_validation(self):
        for kw in ({"max_files": True}, {"max_files": 0}, {"focus": "a"},
                   {"truncated": 1}, {"max_files": 1001}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.make([], **kw)
        with self.assertRaises(ValueError):
            build_map("owner/repo", "main", [])
        with self.assertRaises(ValueError):
            self.make([item("a.py", size=-1)])

    def test_explicit_scope(self):
        a = self.make([item("src/a.py"), item("src2/b.py"), item("docs/a.md")],
                      scope=["src"])
        self.assertEqual([x["path"] for x in a["files"]], ["src/a.py"])

    def test_focus_never_overrides_exclusion(self):
        a = self.make([item(".env"), item("a.py")], focus=[".env"])
        self.assertEqual([x["path"] for x in a["files"]], ["a.py"])

    def test_unknown_sizes_not_invented(self):
        row = item("a.py")
        del row["size"]
        self.assertIsNone(self.make([row])["files"][0]["size"])


    def test_known_credential_directories_and_backup_keys_excluded(self):
        names = [".ssh/config", ".aws/credentials", ".gnupg/private-keys-v1.d/x",
                 "secrets.json.bak", "keys/id_ed25519.old", "private.pem/archive.txt",
                 "config/service.key.bak"]
        result = self.make([item(name) for name in names] + [item("src/a.py")])
        self.assertEqual([x["path"] for x in result["files"]], ["src/a.py"])

    def test_non_tree_ancestor_is_contradictory(self):
        for ancestor in (item("link", mode="120000"), item("regular"),
                         item("submodule", mode="160000", kind="commit")):
            path = ancestor["path"]
            for entries in ([ancestor, item(path+"/child.py")],
                            [item(path+"/child.py"), ancestor]):
                with self.subTest(entries=entries), self.assertRaises(ValueError):
                    self.make(entries)

    def test_partial_tree_can_omit_ancestor(self):
        self.assertEqual(self.make([item("src/a.py")], truncated=True)["files"][0]["path"],
                         "src/a.py")

    def test_conflicting_entries_for_same_path_are_duplicates_in_any_order(self):
        tree = item("src", mode="040000", kind="tree")
        blob = item("src")
        for entries in ([tree, blob], [blob, tree]):
            with self.subTest(entries=entries), self.assertRaisesRegex(ValueError, "Duplicate"):
                self.make(entries)
