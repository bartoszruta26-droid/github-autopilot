"""CI branch readback requires the exact ref and an actual commit object."""
import unittest
from urllib.parse import urlsplit

from autopilot.github_ci_reader import GitHubCIReader

REPO = "example/fixture"
REF = "refs/heads/work"
SHA = "a" * 40
TREE = "b" * 40


class ReferenceObjectScopeTests(unittest.TestCase):
    def test_similar_ref_or_wrong_object_type_is_not_commit_evidence(self):
        for ref, object_type in [("refs/heads/Work", "commit"),
                                 ("refs/tags/work", "commit"),
                                 (REF, "tag"),
                                 (REF, "tree"),
                                 (REF, "commit")]:
            with self.subTest(ref=ref, object_type=object_type):
                calls = []
                def get_json(url, _timeout):
                    calls.append(urlsplit(url).path)
                    if calls[-1].endswith("/git/ref/heads/work"):
                        return {"ref":ref, "object":{"type":object_type,"sha":SHA}}
                    if calls[-1].endswith("/git/commits/" + SHA):
                        return {"sha":SHA,"tree":{"sha":TREE}}
                    self.fail("unexpected read")

                reader = GitHubCIReader(repo=REPO, ref=REF, requirements={11:["unit"]},
                                        event="push", get_json=get_json)
                if ref == REF and object_type == "commit":
                    self.assertEqual(reader.read_ref(REPO, REF, 10), (SHA,TREE))
                    self.assertEqual(len(calls),3)
                else:
                    with self.assertRaisesRegex(ValueError, "Unconfirmed branch reference"):
                        reader.read_ref(REPO, REF, 10)
                    self.assertEqual(len(calls),1)
