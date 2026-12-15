"""An older successful rerun cannot stand in for a newer queued run."""
from itertools import permutations
import unittest
from urllib.parse import urlsplit

from autopilot.ci_diagnostics import diagnose_required_workflows
from autopilot.github_ci_reader import GitHubCIReader
import test_github_ci_reader as fixture


class NewestPendingRunTests(unittest.TestCase):
    def test_newest_run_number_wins_even_with_a_smaller_attempt(self):
        for order in permutations(("older", "newer")):
            with self.subTest(order=order):
                source = fixture.ReaderTests()
                source.setUp()
                rows = {
                    "older": dict(source.run, run_attempt=3),
                    "newer": dict(source.run, id=124, run_number=8, run_attempt=1,
                                  status="queued", conclusion=None),
                }
                paths = []

                def get(url, timeout):
                    path = urlsplit(url).path
                    paths.append(path)
                    if path.endswith("/workflows/11/runs"):
                        return {"total_count": 2, "workflow_runs": [dict(rows[k]) for k in order]}
                    if path.endswith("/runs/124"):
                        return dict(rows["newer"])
                    if path.endswith("/runs/123"):
                        return dict(rows["older"])
                    if path.endswith("/runs/123/attempts/3/jobs"):
                        return {"total_count": 1, "jobs": [dict(source.job, run_attempt=3)]}
                    raise AssertionError(path)

                reader = GitHubCIReader(repo=fixture.REPO, ref=fixture.REF,
                                       requirements={11: ["unit"]}, event="push", get_json=get)
                observed = reader.observe(fixture.REPO, fixture.REF, fixture.SHA, 10)
                self.assertEqual(observed[11]["run"]["id"], 124)
                summary = diagnose_required_workflows(fixture.SHA, requirements={11: ["unit"]},
                                                     observations=observed)
                self.assertFalse(summary["allRequiredPassed"])
                self.assertEqual(summary["workflows"][0]["state"], "WAITING")
                self.assertFalse(any("/jobs" in path or path.endswith("/runs/123") for path in paths))
