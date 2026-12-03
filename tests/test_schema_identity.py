"""Lexical schema constraints must agree with semantic identity validation."""
import json
import re
import unittest
from pathlib import Path
from test_branch_identity import INVALID, VALID

REFS = Path(__file__).resolve().parents[1] / "chatgpt-plugin/skills/github-batch-operator/references"
CP = json.loads((REFS / "checkpoint.schema.json").read_text(encoding="utf-8"))
PORT = json.loads((REFS / "multi-repo.schema.json").read_text(encoding="utf-8"))
P = CP["properties"]
T = P["tasks"]["items"]["properties"]
R = PORT["properties"]["projects"]["items"]["properties"]


class SchemaIdentityTests(unittest.TestCase):
    def assert_pattern(self, schema, invalid, valid):
        # JSON Schema pattern searches rather than implicitly full-matching.
        pattern = schema.get("pattern", "")
        for value in invalid:
            with self.subTest(value=value):
                self.assertIsNone(re.search(pattern, value))
        for value in valid:
            with self.subTest(value=value):
                self.assertIsNotNone(re.search(pattern, value))

    def test_checkpoint_branch_pattern(self):
        self.assert_pattern(P["branch"], INVALID, VALID)

    def test_portfolio_branch_pattern(self):
        self.assert_pattern(R["branch"], INVALID, VALID)

    def test_repository_identity_patterns(self):
        for spec in (P["repository"], R["repository"], PORT["properties"]["lastRepository"]):
            self.assert_pattern(spec, ("./r","o/..","o/r\n","o/r x","/r","o/r/x"),
                                ("o/r","Owner/Repo.name","o/repo-v1"))

    def test_sha_patterns_reject_trailing_linefeed(self):
        for spec in (P["head"], T["commitSha"]):
            self.assert_pattern(spec, ("a"*40+"\n","A"*40,"a"*39), ("a"*40,))

    def test_task_and_operation_identity_patterns(self):
        for spec in (T["id"],T["operationKey"],P["sessionId"]):
            self.assert_pattern(spec, (""," ","\t","a\nb","a\x7fb"), ("one","task 1","żółć"))

    def test_qualified_external_dependency_pattern(self):
        self.assert_pattern(T["externalDependsOn"]["items"],
            ("./r#one","o/..#one","o/r# ","o/r#x\n","o/r#x\x7f","O/R#one","o/r#x#y"),
            ("o/r#one","o/r#task 2","o/r#żółć"))

    def test_nonempty_acceptance_evidence_and_dependency_items(self):
        for spec in (T["acceptance"]["items"],T["evidence"]["items"],T["dependsOn"]["items"]):
            self.assert_pattern(spec, (""," ","\t","\n"), ("proof","two words","line\nproof"))

    def test_done_schema_requires_distinct_evidence(self):
        rules = CP["properties"]["tasks"]["items"]["allOf"]
        done = next(rule["then"]["properties"]["evidence"] for rule in rules
                    if rule["if"]["properties"]["state"]["const"] == "DONE")
        self.assertTrue(done.get("uniqueItems"))
