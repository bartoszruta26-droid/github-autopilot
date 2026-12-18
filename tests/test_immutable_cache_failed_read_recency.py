"""Rejected cache verification must not refresh recency or alter retained bytes."""
import unittest

from autopilot.immutable_cache import ImmutableReadCache, git_blob_sha


class ImmutableCacheFailedReadRecencyTest(unittest.TestCase):
    def test_only_a_verified_hit_changes_eviction_order(self):
        access = dict(scope_id="fixture", authorized=True)
        a, b, c = "docs/a.md", "docs/b.md", "docs/c.md"
        repo, head = "example/project", "a"*40
        for mode, expected_evicted in (
            ("wrong digest", a), ("wrong size", a), ("verified", b),
        ):
            with self.subTest(mode=mode):
                cache = ImmutableReadCache(scope_id="fixture", max_entries=2, max_bytes=8)

                def store(path, bytes_):
                    self.assertTrue(cache.put(
                        repo, head, path, data=bytes_, blob_sha=git_blob_sha(bytes_),
                        observed_size=len(bytes_), complete=True, regular=True, **access,
                    ))

                store(a, b"aa")
                store(b, b"bbb")
                digest = git_blob_sha(b"aa") if mode != "wrong digest" else git_blob_sha(b"xx")
                observation = dict(expected_blob_sha=digest,
                                   expected_size=3 if mode=="wrong size" else 2)
                if mode=="verified":
                    self.assertEqual(cache.get_verified(repo, head, a, **observation, **access),
                                     (git_blob_sha(b"aa"), b"aa"))
                else:
                    with self.assertRaisesRegex(ValueError, "tree identity"):
                        cache.get_verified(repo, head, a, **observation, **access)
                self.assertEqual(cache.stats(**access), {"entries": 2, "bytes": 5})

                store(c, b"c")
                self.assertIsNone(cache.get(repo, head, expected_evicted, **access))
                remaining = (b, b"bbb") if expected_evicted==a else (a, b"aa")
                self.assertEqual(cache.get(repo, head, remaining[0], **access),
                                 (git_blob_sha(remaining[1]), remaining[1]))
                self.assertEqual(cache.get(repo, head, c, **access), (git_blob_sha(b"c"), b"c"))
                self.assertEqual(cache.stats(**access), {"entries": 2, "bytes": len(remaining[1])+1})
