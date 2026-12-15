"""Local fixture for the exact Git reference/tree read contract."""
import unittest
from urllib.parse import urlsplit

from autopilot.github_ci_reader import GitHubCIReader


class RefSnapshotTests(unittest.TestCase):
    def observe(self, *, second_head, response_commit):
        repo, ref, first, tree = "demo/project", "refs/heads/main", "a" * 40, "b" * 40
        reads = []
        def fake_get(url, _timeout):
            path = urlsplit(url).path
            reads.append(path)
            if path.endswith("/git/ref/heads/main"):
                sha = first if len(reads) == 1 else second_head
                return {"ref": ref, "object": {"type": "commit", "sha": sha}}
            if path.endswith("/git/commits/" + first):
                return {"sha": response_commit, "tree": {"sha": tree}}
            self.fail(path)
        obj = GitHubCIReader(repo=repo, ref=ref, requirements={11: ["unit"]},
                             event="push", get_json=fake_get)
        return obj, repo, ref, reads

    def test_ref_change_during_tree_read_is_not_a_snapshot(self):
        obj, repo, ref, reads = self.observe(second_head="c" * 40, response_commit="a" * 40)
        with self.assertRaisesRegex(ValueError, "Branch changed during observation"):
            obj.read_ref(repo, ref, 10)
        self.assertEqual(reads[0], reads[2])

    def test_matching_tree_shape_does_not_offset_wrong_commit_identity(self):
        obj, repo, ref, reads = self.observe(second_head="a" * 40, response_commit="c" * 40)
        with self.assertRaisesRegex(ValueError, "Unconfirmed commit object"):
            obj.read_ref(repo, ref, 10)
        self.assertEqual(len(reads), 2)
