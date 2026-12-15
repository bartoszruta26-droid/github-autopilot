"""CI inventory ambiguity must not produce evidence for either run."""
import unittest
from urllib.parse import urlsplit

from autopilot.github_ci_reader import GitHubCIReader

REPO = "example/fixture"
REF = "refs/heads/work"
SHA = "a" * 40


class AmbiguousRunNumberTest(unittest.TestCase):
    def test_equal_run_numbers_with_distinct_ids_stop_before_reading_jobs(self):
        def row(run_id):
            return dict(id=run_id, workflow_id=11, head_sha=SHA, head_branch="work",
                        run_number=7, run_attempt=1, event="push", status="completed",
                        conclusion="success", updated_at="2026-12-15T08:00:00Z",
                        repository={"full_name": REPO}, head_repository={"full_name": REPO})

        for ids in ((101, 202), (202, 101)):
            calls = []
            def get_json(url, _timeout):
                calls.append(urlsplit(url).path)
                if calls[-1].endswith("/workflows/11/runs"):
                    return {"total_count": 2, "workflow_runs": [row(i) for i in ids]}
                self.fail("no evidence reads are allowed after an ambiguous inventory")

            with self.subTest(ids=ids):
                reader = GitHubCIReader(repo=REPO, ref=REF, requirements={11: ["unit"]},
                                        event="push", get_json=get_json)
                with self.assertRaisesRegex(ValueError, "Ambiguous workflow run number"):
                    reader.observe(REPO, REF, SHA, timeout=10)
                self.assertEqual(len(calls), 1)
