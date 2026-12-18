"""A rejected conflicting write neither replaces bytes nor refreshes recency."""
import unittest

from autopilot.immutable_cache import ImmutableReadCache, git_blob_sha


class ImmutableCacheWriteConflictTest(unittest.TestCase):
    def setUp(self):
        self.cache = ImmutableReadCache(scope_id="fixture", max_bytes=8, max_entries=2)
        self.scope = {"scope_id": "fixture", "authorized": True}
        self.put("old.md", b"old")
        self.put("fresh.md", b"new")

    def put(self, path, data):
        return self.cache.put(
            "fixture/repo", "a" * 40, path, data=data, blob_sha=git_blob_sha(data),
            observed_size=len(data), complete=True, regular=True, **self.scope,
        )

    def get(self, path):
        return self.cache.get("fixture/repo", "a" * 40, path, **self.scope)

    def rejected_write(self):
        with self.assertRaisesRegex(ValueError, "Immutable source identity conflict"):
            self.put("old.md", b"diff")
        self.assertEqual(self.cache.stats(**self.scope), {"bytes": 6, "entries": 2})

    def test_conflict_keeps_verified_original_bytes(self):
        self.rejected_write()
        self.assertEqual(self.get("old.md"), (git_blob_sha(b"old"), b"old"))

    def test_conflict_does_not_refresh_recency_for_next_insert(self):
        self.rejected_write()
        self.assertTrue(self.put("next.md", b"ok"))
        self.assertIsNone(self.get("old.md"))
        self.assertEqual(self.get("fresh.md"), (git_blob_sha(b"new"), b"new"))
        self.assertEqual(self.get("next.md"), (git_blob_sha(b"ok"), b"ok"))
        self.assertEqual(self.cache.stats(**self.scope), {"bytes": 5, "entries": 2})
