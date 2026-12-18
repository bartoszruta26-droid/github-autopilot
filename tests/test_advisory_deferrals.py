"""Characterize read-only deferral projection on fictional observations."""
from copy import deepcopy
import unittest

from autopilot.advisory_deferrals import collect_deferrals, summarize_deferrals
from autopilot.parallel_wave import plan_wave
from autopilot.run_reporting import summarize_runs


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

    def test_deferral_rows_cannot_enter_verified_run_totals(self):
        observations = [
            record("match", [task("fixture/alpha")], {"one": "START_LIMIT"}),
            record("miss", [], {"one": "DEPENDENCY_UNVERIFIED"}),
            record("ambiguous", [task("fixture/alpha"), task("fixture/beta")],
                   {"one": "BRANCH_OCCUPIED"}),
        ]
        rows = collect_deferrals(observations)
        self.assertEqual(len(rows["matched"]), 1)
        self.assertEqual({row["mapping"] for row in rows["unresolved"]},
                         {"UNKNOWN", "AMBIGUOUS"})
        for kind in ("HOST", "SYNTHETIC"):
            kwargs = {"authorized": True, "observation": kind}
            empty = summarize_runs([], **kwargs)
            self.assertEqual((empty["runs"], empty["verifiedUnits"]), (0, 0))
            self.assertIsNone(empty["unitsPerRunHour"])
            for row in rows["matched"] + rows["unresolved"]:
                with self.subTest(kind=kind, source=row["observationId"]):
                    with self.assertRaisesRegex(ValueError, "Invalid run report fields"):
                        summarize_runs([row], **kwargs)

    def test_summary_counts_rows_without_exposing_identity_or_reasons(self):
        real = task("fixture/private", "SensitiveBranch", ident="PrivateTask")
        other = task("fixture/other", "OtherBranch", ident="PrivateTask")
        sample = [
            record("private-one", [real], {"PrivateTask": "sensitive reason"}),
            record("private-two", [real], {"PrivateTask": "another reason"}),
            record("private-three", [real, other], {"PrivateTask": "START_LIMIT"}),
            record("private-four", [], {"not present": "BRANCH_OCCUPIED"}),
        ]
        before = deepcopy(sample)
        for data in (sample, list(reversed(sample))):
            self.assertEqual(summarize_deferrals(data, authorized=True), {
                "observationType": "ADVISORY_ONLY",
                "matchedRows": 2, "unknownRows": 1, "ambiguousRows": 1,
            })
        self.assertEqual(sample, before)

    def test_unauthorized_summary_does_not_read_inventory(self):
        def do_not_read():
            raise AssertionError("inventory was read while unauthorized")
            yield
        for approval in (False, None, 1):
            with self.subTest(approval=approval), self.assertRaises(PermissionError):
                summarize_deferrals(do_not_read(), authorized=approval)
