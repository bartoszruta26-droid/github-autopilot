"""A partial CI jobs inventory is not reused after a read failure."""
import unittest
from urllib.parse import parse_qs, urlsplit

from autopilot.ci_diagnostics import diagnose_required_workflows
from autopilot.github_ci_reader import GitHubCIReader, PAGE_SIZE


class FreshJobInventoryAfterReadFailureTest(unittest.TestCase):
    def test_timeout_on_second_page_requires_new_first_page(self):
        repo, ref = "demo/example", "refs/heads/work"
        sha = "a"*40
        run = dict(id=70, workflow_id=31, head_sha=sha, head_branch="work",
                   run_number=2, run_attempt=1, event="push", status="completed",
                   conclusion="success", updated_at="2026-12-15T03:00:00Z",
                   repository={"full_name": repo}, head_repository={"full_name": repo})
        pages = []
        fail_second = True

        def transit(url, timeout):
            parsed = urlsplit(url)
            if parsed.path.endswith("/workflows/31/runs"):
                return {"total_count":1,"workflow_runs":[dict(run)]}
            if parsed.path.endswith("/runs/70"):
                return dict(run)
            if parsed.path.endswith("/runs/70/attempts/1/jobs"):
                page = int(parse_qs(parsed.query)["page"][0])
                pages.append(page)
                if page == 2 and fail_second:
                    raise TimeoutError("Synthetic second-page timeout")
                start = (page-1)*PAGE_SIZE
                count = PAGE_SIZE if page == 1 else 1
                return {"total_count":PAGE_SIZE+1,"jobs":[
                    dict(id=1000+i, run_id=70, run_attempt=1, head_sha=sha,
                         name="required" if i==PAGE_SIZE else f"optional-{i}",
                         status="completed", conclusion="success")
                    for i in range(start,start+count)
                ]}
            raise AssertionError(parsed.path)

        reader = GitHubCIReader(repo=repo, ref=ref, requirements={31:["required"]},
                               event="push", get_json=transit)
        with self.assertRaisesRegex(TimeoutError, "Synthetic second-page timeout"):
            reader.observe(repo,ref,sha,10)
        self.assertEqual(pages,[1,2])
        fail_second = False
        observed = reader.observe(repo,ref,sha,10)
        self.assertEqual(pages,[1,2,1,2])
        result = diagnose_required_workflows(sha, requirements={31:["required"]},
                                             observations=observed)
        self.assertTrue(result["allRequiredPassed"])
