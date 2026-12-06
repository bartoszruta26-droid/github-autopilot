"""Portable bootstrap decisions are advisory; no host is simulated as real."""
import unittest
from autopilot.repository_bridge import (CENTRAL_SOURCE, inspect_adapter,
                                         plan_repository_bootstrap)

HEAD = "a" * 40
SOURCE = "b" * 40
BLOB = "c" * 40
PARENT = {"path": ".autopilot", "type": "tree", "mode": "040000"}
CONFIG = {"path": ".autopilot/config.json", "type": "blob", "mode": "100644", "sha": BLOB}


class RepositoryBridgeTests(unittest.TestCase):
    def plan(self, **kwargs):
        return plan_repository_bootstrap(**{
            "target_repository": "Owner/Other", "target_head": HEAD,
            "entries": [], "github_available": True, "repo_access": True,
            **kwargs})

    def test_native_without_adapter_continues(self):
        result = self.plan(native_version="0.43.3-6.8")
        self.assertEqual(result["mode"], "NATIVE")
        self.assertEqual(result["adapter"]["status"], "ADAPTER_ABSENT")
        self.assertEqual(result["nextAction"], "READ_PROJECT_RULES_AND_QUEUE")
        self.assertFalse(result["executionVerified"])

    def test_fallback_keeps_separate_source_and_target(self):
        result = self.plan(fallback_repository=CENTRAL_SOURCE, fallback_sha=SOURCE,
                           fallback_version="0.43.3-6.8", fallback_authorized=True)
        self.assertEqual(result["mode"], "FALLBACK")
        self.assertEqual((result["sourceRepo"], result["sourceSha"]), (CENTRAL_SOURCE, SOURCE))
        self.assertEqual((result["targetRepo"], result["targetHead"]), ("owner/other", HEAD))
        self.assertEqual(result["nextAction"], "READ_PROJECT_RULES_AND_QUEUE")

    def test_foreign_source_not_treated_as_central_fallback(self):
        result = self.plan(fallback_repository="other/engine", fallback_sha=SOURCE,
                           fallback_version="0.43.3-6.8", fallback_authorized=True)
        self.assertEqual(result["mode"], "BLOCKED")
        result = self.plan(direct_authorized=True)
        self.assertEqual(result["mode"], "DIRECT_GITHUB")
        self.assertIsNone(result["version"])
        self.assertIsNone(result["sourceRepo"])

    def test_direct_does_not_bypass_github_or_target_access(self):
        for flag in ("github_available", "repo_access"):
            with self.subTest(flag=flag):
                result = self.plan(direct_authorized=True, **{flag: False})
                self.assertEqual(result["mode"], "BLOCKED")

    def test_adapter_presence_is_metadata_only(self):
        result = self.plan(native_version="0.43.3-6.8", entries=[CONFIG, PARENT])
        self.assertEqual(result["adapter"]["status"], "ADAPTER_PRESENT")
        self.assertEqual(result["adapter"]["blobSha"], BLOB)
        self.assertEqual(result["nextAction"], "READ_ADAPTER_AND_PROJECT_RULES")
        self.assertFalse(result["executionVerified"])

    def test_truncated_tree_does_not_prove_absence_or_parent(self):
        for entries in ([], [CONFIG]):
            result = inspect_adapter("owner/other", HEAD, entries, truncated=True)
            self.assertEqual(result["status"], "UNKNOWN")

    def test_reject_symlink_executable_and_missing_parent(self):
        for entries in ([CONFIG], [PARENT, {**CONFIG, "mode":"120000"}],
                        [PARENT, {**CONFIG, "mode":"100755"}],
                        [{**PARENT, "type":"blob", "mode":"120000"}, CONFIG],
                        [PARENT, {**CONFIG, "sha":"main"}]):
            with self.subTest(entries=entries):
                result = self.plan(native_version="0.43.3-6.8", entries=entries)
                self.assertEqual(result["adapter"]["status"], "ADAPTER_REJECTED")
                self.assertEqual(result["nextAction"], "READ_PROJECT_RULES_AND_QUEUE")

    def test_reject_ambiguous_metadata_and_unpinned_identity(self):
        for kwargs in ({"entries":[CONFIG, CONFIG]}, {"target_head":"main"},
                       {"fallback_repository":CENTRAL_SOURCE, "fallback_sha":"main"},
                       {"direct_authorized":"true"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.plan(**kwargs)
