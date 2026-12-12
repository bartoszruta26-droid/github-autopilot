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

    def test_new_chat_rejects_foreign_checkpoint_before_reusing_target(self):
        from autopilot.repository_bridge import bind_chat_scope
        base = dict(repository="owner/other", branch="main",
                    session_id="chat-b", observed_head=HEAD, authorized=True)
        for changes in ({"repository": "owner/previous"}, {"branch": "old"},
                        {"sessionId": "chat-a"}):
            cp = {"repository": "owner/other", "branch": "main",
                  "sessionId": "chat-b", "head": HEAD, "tasks": [], **changes}
            with self.subTest(changes=changes):
                self.assertEqual(bind_chat_scope(**base, checkpoint=cp)["action"],
                                 "REVIEW_SCOPE")
        cp = {"repository": "Owner/Other", "branch": "main",
              "sessionId": "chat-b", "head": SOURCE, "tasks": []}
        self.assertEqual(bind_chat_scope(**base, checkpoint=cp)["action"],
                         "RECONCILE_HEAD")
        cp["head"] = HEAD
        self.assertEqual(bind_chat_scope(**base, checkpoint=cp)["action"], "RESUME")
        self.assertEqual(bind_chat_scope(**base, checkpoint=None)["action"], "INITIALIZE")
        self.assertEqual(bind_chat_scope(**{**base, "observed_head": None},
                                         checkpoint=cp)["action"], "OBSERVE_HEAD")
        self.assertEqual(bind_chat_scope(**{**base, "authorized": False},
                                         checkpoint=cp)["action"], "BLOCKED")

    def test_short_name_resolution_never_selects_backup_or_source_repo(self):
        from autopilot.repository_bridge import resolve_chat_target
        candidates = ["Owner/biofeedback", "Owner/Biofeedback_backup",
                      "Owner/Biofeedback_backup2", CENTRAL_SOURCE]
        def resolve(name, rows=candidates, **kw):
            return resolve_chat_target(name, rows, **{"complete": True, **kw})
        exact = resolve("BIOFEEDBACK")
        self.assertEqual((exact["action"], exact["repository"]),
                         ("VERIFY_TARGET_ACCESS", "Owner/biofeedback"))
        self.assertFalse(exact["accessVerified"])
        self.assertEqual(resolve("bio", candidates)["action"], "TARGET_NOT_FOUND")
        other = candidates + ["Other/biofeedback"]
        self.assertEqual(resolve("biofeedback", other)["action"], "REVIEW_SCOPE")
        self.assertEqual(resolve("biofeedback", other, owner="owner")["repository"],
                         "Owner/biofeedback")
        self.assertEqual(resolve("Other/biofeedback", other, complete=False)["repository"],
                         "Other/biofeedback")
        self.assertEqual(resolve("biofeedback", candidates, complete=False)["action"],
                         "OBSERVE_TARGETS")
        self.assertEqual(resolve("biofeedback", candidates, owner="Owner",
                                 complete=False)["repository"], "Owner/biofeedback")
        self.assertEqual(resolve("missing", candidates, complete=False)["action"],
                         "OBSERVE_TARGETS")
        for bad in ("..", "owner/..", "repo?query"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                resolve(bad)

    def test_native_without_adapter_continues(self):
        result = self.plan(native_version="0.43.3-6.8")
        self.assertEqual(result["mode"], "NATIVE")
        self.assertEqual(result["adapter"]["status"], "ADAPTER_ABSENT")
        self.assertEqual(result["nextAction"], "READ_PROJECT_RULES_AND_QUEUE")
        self.assertFalse(result["executionVerified"])

    def test_native_ignores_unneeded_fallback_observation(self):
        for fallback in (
                {"fallback_repository": CENTRAL_SOURCE},
                {"fallback_repository": CENTRAL_SOURCE, "fallback_sha": "main",
                 "fallback_version": "unknown"},
                {"fallback_repository": "other/engine", "fallback_sha": SOURCE,
                 "fallback_version": "0.43.3-6.8"}):
            with self.subTest(fallback=fallback):
                result = self.plan(native_version="0.43.3-6.8", **fallback)
                self.assertEqual(result["mode"], "NATIVE")
                self.assertIsNone(result["sourceRepo"])
                self.assertIsNone(result["sourceSha"])
                self.assertEqual(result["targetRepo"], "owner/other")
                self.assertFalse(result["executionVerified"])
                self.assertEqual(self.plan(native_version="0.43.3-6.8",
                    repo_access=False, **fallback)["mode"], "BLOCKED")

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

    def test_known_fallback_without_commit_allows_independent_direct_scope(self):
        observations = dict(fallback_repository=CENTRAL_SOURCE,
                            fallback_version="0.43.3-6.15", fallback_authorized=True)
        for direct, access, available, expected in (
                (True, True, True, "DIRECT_GITHUB"),
                (False, True, True, "BLOCKED"),
                (True, False, True, "BLOCKED"),
                (True, True, False, "BLOCKED")):
            with self.subTest(direct=direct, access=access, available=available):
                result = self.plan(**observations, direct_authorized=direct,
                                   repo_access=access, github_available=available)
                self.assertEqual(result["mode"], expected)
                self.assertIsNone(result["sourceRepo"])
                self.assertIsNone(result["sourceSha"])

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


class BoundedAdapterReadTests(unittest.TestCase):
    def setUp(self):
        from autopilot.immutable_cache import git_blob_sha
        self.data = b'{"profile":"fixture"}'
        self.config = {**CONFIG, "sha": git_blob_sha(self.data), "size": len(self.data)}
        self.calls = []

    def observation(self, **kw):
        return {"repository": "owner/other", "head": HEAD, "path": CONFIG["path"],
                "data": self.data, "complete": True, "regular": True, **kw}

    def fetch(self, *args):
        self.calls.append(args)
        return self.observation()

    def load(self, **kw):
        from autopilot.repository_bridge import load_repository_adapter
        return load_repository_adapter(**{
            "repository": "Owner/Other", "head": HEAD, "entries": [PARENT, self.config],
            "fetch": self.fetch, "authorized": True, **kw})

    def test_exact_bytes_and_identity_checked_once(self):
        result = self.load(max_bytes=32)
        self.assertEqual(self.calls, [("owner/other", HEAD, CONFIG["path"], 32)])
        self.assertEqual(result["status"], "ADAPTER_VERIFIED")
        self.assertEqual(result["fetchCalls"], 1)
        self.assertEqual(result["sizeBytes"], len(self.data))
        self.assertEqual(result["config"], {"profile": "fixture"})
        self.assertFalse(result["executionVerified"])

    def test_optional_absent_rejected_unknown_and_large_do_not_fetch(self):
        for entries, truncated, expected in (
                ([], False, "ADAPTER_ABSENT"),
                ([], True, "UNKNOWN"),
                ([PARENT, CONFIG], False, "ADAPTER_SIZE_UNKNOWN"),
                ([PARENT, {**self.config, "size": 65537}], False, "ADAPTER_OVER_BUDGET"),
                ([PARENT, {**self.config, "mode": "120000"}], False, "ADAPTER_REJECTED")):
            with self.subTest(expected=expected):
                result = self.load(entries=entries, truncated=truncated)
                self.assertEqual(result["status"], expected)
                self.assertEqual(result["fetchCalls"], 0)
                self.assertIsNone(result["config"])
        self.assertEqual(self.calls, [])

    def test_scope_and_budget_required_before_fetch(self):
        with self.assertRaises(PermissionError):
            self.load(authorized=False)
        for limit in (False, 0, 65537, 1.5):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                self.load(max_bytes=limit)
        self.assertEqual(self.calls, [])

    def test_reject_foreign_stale_incomplete_and_wrong_bytes(self):
        for kw in ({"repository": "other/repo"}, {"head": SOURCE},
                   {"path": "other.json"}, {"complete": False},
                   {"regular": False}, {"data": b"x" * len(self.data)}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.load(fetch=lambda *args: self.observation(**kw))

    def test_absence_and_invalid_json_remain_distinct(self):
        from autopilot.immutable_cache import git_blob_sha
        self.assertEqual(self.load(fetch=lambda *args: None)["status"], "ADAPTER_READ_MISSING")
        for data in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e999}',
                     b'[]', b'\xff', b'{"x":'):
            with self.subTest(data=data):
                self.data = data
                self.config = {**CONFIG, "sha": git_blob_sha(data), "size": len(data)}
                result = self.load()
                self.assertEqual(result["status"], "ADAPTER_INVALID_JSON")
                self.assertIsNone(result["config"])
                self.assertFalse(result["executionVerified"])

    def test_callback_cannot_change_admitted_size_or_blob(self):
        def fetch(*args):
            self.config["sha"] = SOURCE
            self.config["size"] = 0
            return self.observation()
        self.assertEqual(self.load(fetch=fetch)["status"], "ADAPTER_VERIFIED")
