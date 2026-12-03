"""Literal branch identities must not be interpreted as revisions or refspecs."""
import subprocess
import unittest

from autopilot.checkpoint import validate_checkpoint
from autopilot.concurrency import session_state_key
from autopilot.operation_guard import preflight
from autopilot.project_memory import classify_memory

HEAD = "a" * 40
INVALID = ("", " ", "HEAD", "-main", "a..b", "a@{1}", "a b", "a~b",
           "a^b", "a:b", "a?b", "a*b", "a[b", "a\\b", "a\nb", "a\x7fb",
           "/main", "main/", "a//b", ".main", "a/.b", "a.lock/b", "a/b.lock", "a/b.")
VALID = ("main", "Main", "feat/0.39.5", "release/v1.2-rc", "a/-b", "feature/żółć")


def checkpoint(branch):
    return {"version":1,"repository":"o/r","branch":branch,"head":HEAD,"tasks":[]}


def gate(branch):
    return preflight(repository="o/r", branch=branch, planned_head=HEAD,
        observed_head=HEAD, authorized=True, mode="ACT", allowed_paths=["src"],
        changed_paths=["src/a.py"], rules_reviewed=True)


def memory(branch, records=()):
    return classify_memory(list(records), repository="o/r", branch=branch,
        head=HEAD, observed_blobs={}, authorized=True)


class BranchIdentityTests(unittest.TestCase):
    def assert_rejects(self, operation):
        for name in INVALID:
            with self.subTest(branch=name), self.assertRaises(ValueError):
                operation(name)

    def test_checkpoint_rejects_invalid_literal_branches(self):
        self.assert_rejects(lambda branch: validate_checkpoint(checkpoint(branch)))

    def test_session_namespace_rejects_invalid_literal_branches(self):
        self.assert_rejects(lambda branch: session_state_key("o/r", branch, "session"))

    def test_write_gate_rejects_invalid_literal_branches(self):
        self.assert_rejects(gate)

    def test_memory_scope_rejects_invalid_literal_branches(self):
        self.assert_rejects(memory)

    def test_memory_record_rejects_invalid_literal_branches(self):
        for name in INVALID:
            row = {"id":"M1","kind":"FACT","summary":"fixture","repository":"o/r",
                   "branch":name,"head":HEAD,"sources":[{"path":"src/a.py","blobSha":HEAD}],
                   "visibility":"PUBLIC_SAFE","verified":True}
            with self.subTest(branch=name), self.assertRaises(ValueError):
                memory("main", [row])

    def test_valid_literal_branches_remain_supported(self):
        for name in VALID:
            with self.subTest(branch=name):
                validate_checkpoint(checkpoint(name))
                self.assertRegex(session_state_key("o/r",name,"session"),r"^[a-f0-9]{64}$")
                self.assertTrue(gate(name)["ready"])
                self.assertEqual(memory(name)["branch"], name)

    def test_fixture_names_match_git_branch_validation(self):
        for name in INVALID + VALID:
            with self.subTest(branch=name):
                result = subprocess.run(["git","check-ref-format","--branch",name],
                    capture_output=True, check=False)
                self.assertEqual(result.returncode == 0, name in VALID)
