"""A changing paginated job inventory must not be treated as a snapshot."""
from urllib.parse import urlsplit, parse_qs
import unittest
from unittest.mock import patch

from autopilot.github_ci_reader import GitHubCIReader


class CIJobInventoryDriftTests(unittest.TestCase):
    def test_changed_total_stops_observation_before_run_is_read_again(self):
        repo, ref, sha = "demo/fixture", "refs/heads/main", "a" * 40
        run = {"id": 12, "workflow_id": 11, "head_sha": sha, "head_branch": "main",
               "run_number": 1, "run_attempt": 2, "event": "push", "status": "completed",
               "conclusion": "success", "updated_at": "2026-12-15T00:00:00Z",
               "head_repository": {"full_name": repo}, "repository": {"full_name": repo}}
        pages = []
        run_reads = []

        def get(url, _timeout):
            parsed = urlsplit(url)
            if parsed.path.endswith("/workflows/11/runs"):
                return {"total_count": 1, "workflow_runs": [run]}
            if parsed.path.endswith("/runs/12"):
                run_reads.append(parsed.path)
                return run
            if parsed.path.endswith("/runs/12/attempts/2/jobs"):
                q = parse_qs(parsed.query)
                self.assertEqual(q["per_page"], ["2"])
                page = int(q["page"][0])
                pages.append(page)
                return {1: {"total_count": 3, "jobs": [{"id": 1}, {"id": 2}]},
                        2: {"total_count": 4, "jobs": [{"id": 3}, {"id": 4}]}}[page]
            self.fail(url)

        with patch("autopilot.github_ci_reader.PAGE_SIZE", 2):
            reader = GitHubCIReader(repo=repo, ref=ref, requirements={11: ["unit"]},
                                   event="push", get_json=get)
            with self.assertRaisesRegex(ValueError, "^CI inventory changed$"):
                reader.observe(repo, ref, sha, 10)
        self.assertEqual(pages, [1, 2])
        self.assertEqual(len(run_reads), 1)
