"""A successful transport response is not evidence after the budget ends."""
import unittest
from unittest.mock import patch

from autopilot.github_ci_reader import GitHubCIReader


class LateTreeResponseTests(unittest.TestCase):
    def test_exact_deadline_drops_a_late_commit_tree_before_branch_recheck(self):
        repo, ref, sha, tree = "fixture/project", "refs/heads/work", "a"*40, "b"*40
        for final_time, late in ((11.999, False), (12.0, True)):
            with self.subTest(final_time=final_time):
                clock, calls = [10.0], []

                def get_json(path, remaining):
                    self.assertGreater(remaining, 0)
                    calls.append(path)
                    if path.endswith("/git/commits/"+sha):
                        clock[0] = final_time
                        return {"sha":sha,"tree":{"sha":tree}}
                    self.assertTrue(path.endswith("/git/ref/heads/work"))
                    return {"ref":ref,"object":{"type":"commit","sha":sha}}

                reader = GitHubCIReader(repo=repo,ref=ref,requirements={11:["unit"]},
                                        event="push",get_json=get_json)
                with patch("autopilot.github_ci_reader.time.monotonic",side_effect=lambda: clock[0]):
                    if late:
                        with self.assertRaisesRegex(TimeoutError, "observation exceeded budget"):
                            reader.read_ref(repo,ref,2)
                    else:
                        self.assertEqual(reader.read_ref(repo,ref,2),(sha,tree))
                self.assertEqual(len(calls),2 if late else 3)
