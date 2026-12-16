"""Characterize read-only deferral projection on fictional observations."""
from copy import deepcopy
import unittest

from autopilot.advisory_deferrals import collect_deferrals
from autopilot.parallel_wave import plan_wave


def task(repo, branch="Draft", ident="one"):
    head = "a" * 40
    return dict(repository=repo, branch=branch, taskId=ident, head=head,
                observedHead=head, dependenciesVerified=True, priority=1)


def record(ident, tasks, deferred):
    return {"observationId": ident, "tasks": tasks,
            "plan": {"execution": "ADVISORY_ONLY", "deferred": deferred}}


class AdvisoryDeferralsTests(unittest.TestCase):
    def test_separate_plans_keep_repo_and_branch_identity(self):
        rows = [task("Fixture/Alpha"), task("fixture/beta", "draft")]
        samples = []
        for n, row in enumerate(rows):
            plan = plan_wave([row], [], authorized=True)
            samples.append({"observationId": str(n), "tasks": [row], "plan": plan})
        before = deepcopy(samples)
        result = collect_deferrals(reversed(samples))
        self.assertEqual([(x["repository"], x["taskId"], x["branch"])
                          for x in result["matched"]],
                         [("fixture/alpha", "one", "Draft"), ("fixture/beta", "one", "draft")])
        self.assertEqual(result["unresolved"], [])
        self.assertNotIn("verifiedUnits", result)
        self.assertEqual(samples, before)

    def test_lookup_never_crosses_observations(self):
        result = collect_deferrals([
            record("earlier", [task("fixture/alpha", ident="known")], {}),
            record("later", [task("fixture/beta")],
                   {"known": "START_LIMIT", "one": "BRANCH_OCCUPIED"}),
        ])
        self.assertEqual(result["matched"][0]["repository"], "fixture/beta")
        self.assertEqual(result["unresolved"], [
            {"observationId": "later", "taskId": "known",
             "reason": "START_LIMIT", "mapping": "UNKNOWN"},
        ])

    def test_ambiguous_source_and_case_variants_are_distinct(self):
        a = task("OWNER/Repo", "Draft")
        b = task("owner/repo", "draft")
        result = collect_deferrals([
            record("first", [a], {"one": "START_LIMIT"}),
            record("second", [b], {"one": "START_LIMIT"}),
            record("invalid", [a, b], {"one": "START_LIMIT"}),
        ])
        self.assertEqual([(x["repository"], x["branch"]) for x in result["matched"]],
                         [("owner/repo", "Draft"), ("owner/repo", "draft")])
        self.assertEqual(result["unresolved"][0]["mapping"], "AMBIGUOUS")
