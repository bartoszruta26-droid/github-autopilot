"""A zero-byte cache can retain empty verified files, but not nonempty files."""
import unittest

from autopilot.immutable_cache import ImmutableReadCache, git_blob_sha

SHA = "a" * 40
REPO = "fixture/repo"
SCOPE = {"scope_id": "fixture", "authorized": True}


class ZeroByteCacheTest(unittest.TestCase):
    def test_zero_byte_limit_still_obeys_entry_count_and_does_not_evict_on_rejection(self):
        cache = ImmutableReadCache(scope_id="fixture", max_bytes=0, max_entries=2)

        def put(path, data):
            return cache.put(REPO, SHA, path, data=data, blob_sha=git_blob_sha(data),
                             observed_size=len(data), complete=True, regular=True, **SCOPE)

        def get(path):
            return cache.get_verified(REPO, SHA, path, expected_size=0,
                                      expected_blob_sha=git_blob_sha(b""), **SCOPE)

        self.assertTrue(put("a.md", b""))
        self.assertTrue(put("b.md", b""))
        self.assertFalse(put("nonempty.md", b"x"))
        self.assertEqual(cache.stats(**SCOPE), {"entries":2, "bytes":0})
        self.assertTrue(put("c.md", b""))
        self.assertIsNone(get("a.md"))
        self.assertEqual(get("b.md"), (git_blob_sha(b""), b""))
        self.assertEqual(get("c.md"), (git_blob_sha(b""), b""))
        self.assertEqual(cache.stats(**SCOPE), {"entries":2, "bytes":0})
