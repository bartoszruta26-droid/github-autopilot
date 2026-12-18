"""Only a tree-verified read refreshes the cache's data order."""
import unittest

from autopilot.immutable_cache import ImmutableReadCache, git_blob_sha


class CacheVerifiedReadOrderTest(unittest.TestCase):
    def test_graph_of_reads_matches_next_eviction(self):
        for expectation, survivor in (("matching", "older.md"),
                                      ("different_digest", "newer.md"),
                                      ("different_size", "newer.md")):
            with self.subTest(expectation=expectation):
                cache = ImmutableReadCache(scope_id="fixture", max_entries=2, max_bytes=8)
                scope = {"scope_id": "fixture", "authorized": True}
                repo, sha = "fixture/repo", "a" * 40
                data = {"older.md": b"old", "newer.md": b"new", "added.md": b"add"}

                def put(name):
                    payload = data[name]
                    return cache.put(repo, sha, name, data=payload,
                                     blob_sha=git_blob_sha(payload), observed_size=len(payload),
                                     complete=True, regular=True, **scope)

                def read_older():
                    return cache.get_verified(repo, sha, "older.md",
                        expected_blob_sha=git_blob_sha(b"alt" if expectation == "different_digest" else b"old"),
                        expected_size=4 if expectation == "different_size" else 3, **scope)

                self.assertTrue(put("older.md"))
                self.assertTrue(put("newer.md"))
                if expectation == "matching":
                    self.assertEqual(read_older(), (git_blob_sha(b"old"), b"old"))
                else:
                    with self.assertRaisesRegex(ValueError, "does not match observed tree identity"):
                        read_older()
                self.assertEqual(cache.stats(**scope), {"bytes": 6, "entries": 2})
                self.assertTrue(put("added.md"))
                removed = "newer.md" if survivor == "older.md" else "older.md"
                self.assertIsNone(cache.get(repo, sha, removed, **scope))
                self.assertEqual(cache.get(repo, sha, survivor, **scope),
                                 (git_blob_sha(data[survivor]), data[survivor]))
                self.assertEqual(cache.get(repo, sha, "added.md", **scope),
                                 (git_blob_sha(b"add"), b"add"))
