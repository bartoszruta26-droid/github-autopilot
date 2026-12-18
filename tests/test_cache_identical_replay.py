import unittest

from autopilot.immutable_cache import ImmutableReadCache, git_blob_sha


class CacheIdenticalReplayTests(unittest.TestCase):
    def test_identical_replay_refreshes_recency_without_recounting_bytes(self):
        for capacity, entry_limit in ((7, 3), (10, 2)):
            with self.subTest(capacity=capacity, entries=entry_limit):
                cache = ImmutableReadCache(scope_id="offline", max_bytes=capacity,
                                           max_entries=entry_limit)
                opts = {"scope_id": "offline", "authorized": True}
                sha = "a" * 40

                def put(path, data, repo="owner/repo"):
                    return cache.put(repo, sha, path, data=data, blob_sha=git_blob_sha(data),
                                     observed_size=len(data), complete=True, regular=True, **opts)

                self.assertTrue(put("a.txt", b"aaaa"))
                self.assertTrue(put("b.txt", b"bb"))
                for _ in range(3):
                    self.assertTrue(put("a.txt", b"aaaa", repo="Owner/Repo"))
                    self.assertEqual(cache.stats(**opts), {"entries": 2, "bytes": 6})

                self.assertTrue(put("c.txt", b"ccc"))
                self.assertIsNone(cache.get("owner/repo", sha, "b.txt", **opts))
                self.assertEqual(cache.get("owner/repo", sha, "a.txt", **opts),
                                 (git_blob_sha(b"aaaa"), b"aaaa"))
                self.assertEqual(cache.get("owner/repo", sha, "c.txt", **opts),
                                 (git_blob_sha(b"ccc"), b"ccc"))
                self.assertEqual(cache.stats(**opts), {"entries": 2, "bytes": 7})


if __name__ == "__main__":
    unittest.main()
