"""A larger admission may need several evictions, not just one."""
import unittest

from autopilot.immutable_cache import ImmutableReadCache, git_blob_sha


class MultiEvictionTests(unittest.TestCase):
    def test_zero_byte_old_entry_does_not_satisfy_byte_capacity(self):
        cache = ImmutableReadCache(scope_id="fixture", max_bytes=8, max_entries=5)
        scope = dict(scope_id="fixture", authorized=True)
        repo, head = "fixture/project", "a" * 40

        def put(path, data):
            return cache.put(repo, head, path, data=data, blob_sha=git_blob_sha(data),
                             observed_size=len(data), complete=True, regular=True, **scope)

        for path, data in [("empty", b""), ("a", b"aaa"), ("b", b"bbb"), ("keep", b"c")]:
            self.assertTrue(put(path, data))
        self.assertEqual(cache.stats(**scope), {"entries": 4, "bytes": 7})
        self.assertTrue(put("incoming", b"dddddd"))
        self.assertEqual(cache.stats(**scope), {"entries": 2, "bytes": 7})
        for path in ("empty", "a", "b"):
            self.assertIsNone(cache.get(repo, head, path, **scope))
        self.assertEqual(cache.get(repo, head, "keep", **scope), (git_blob_sha(b"c"), b"c"))
        self.assertEqual(cache.get(repo, head, "incoming", **scope),
                         (git_blob_sha(b"dddddd"), b"dddddd"))
        self.assertTrue(put("fill", b"x"))
        self.assertEqual(cache.stats(**scope), {"entries": 3, "bytes": 8})
