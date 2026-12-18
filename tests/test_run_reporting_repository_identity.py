"""Aggregate work identity follows repository identity, not display case."""
import unittest

from autopilot.run_reporting import summarize_runs
from test_run_reporting import run


class RepositoryIdentityTest(unittest.TestCase):
    @staticmethod
    def aggregate(*rows):
        return summarize_runs(rows, authorized=True, observation="SYNTHETIC")

    def test_duplicate_completion_cannot_be_counted_under_case_variant(self):
        first = run("same", repo="Fixture/Library")
        second = run("same", repo="fixture/library", runId="separate", evidenceRef="fixture-receipt")
        for cp in (second["baseline"], second["checkpoint"]):
            cp.update(sessionId="other", branch="another")
        for rows in ((first, second), (second, first)):
            with self.subTest(first=rows[0]["runId"]):
                with self.assertRaisesRegex(ValueError, "Repeated logical completion"):
                    self.aggregate(*rows)

    def test_identical_operation_in_distinct_repository_remains_distinct(self):
        first = run("alpha", repo="Fixture/Library")
        second = run("beta", repo="Fixture/Other")
        second["checkpoint"]["tasks"][0]["operationKey"] = "op-alpha"
        self.assertEqual(self.aggregate(first, second)["verifiedUnits"], 2)

    def test_operation_case_alias_is_not_counted_under_a_different_task(self):
        first = run("alpha", repo="Fixture/Library")
        second = run("beta", repo="fixture/library")
        second["checkpoint"]["tasks"][0]["operationKey"] = "op-alpha"
        with self.assertRaisesRegex(ValueError, "Repeated logical completion"):
            self.aggregate(first, second)
