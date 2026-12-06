import unittest
from autopilot.immutable_cache import ImmutableReadCache,git_blob_sha

SHA="a"*40

class ImmutableCacheTests(unittest.TestCase):
    def setUp(self):
        self.cache=ImmutableReadCache(scope_id="session",max_bytes=8,max_entries=2)

    def put(self,path="src/a.py",data=b"abc",**kw):
        return self.cache.put("Owner/Repo",SHA,path,**{"data":data,
            "blob_sha":git_blob_sha(data),"observed_size":len(data),"complete":True,
            "regular":True,"scope_id":"session","authorized":True,**kw})

    def get(self,path="src/a.py",**kw):
        return self.cache.get("owner/repo",SHA,path,**{"scope_id":"session","authorized":True,**kw})

    def test_exact_bytes_and_immutable_identity(self):
        self.assertTrue(self.put())
        self.assertEqual(self.get(),(git_blob_sha(b"abc"),b"abc"))
        with self.assertRaisesRegex(ValueError,"identity conflict"):
            self.put(data=b"def")

    def test_incomplete_or_wrong_digest_cannot_enter_cache(self):
        for kw in ({"complete":False},{"regular":False},{"blob_sha":"b"*40},
                   {"observed_size":2}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.put(**kw)
        self.assertIsNone(self.get())

    def test_scope_and_current_authorization_required_even_for_hit(self):
        self.put()
        for kw in ({"scope_id":"different"},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(PermissionError):
                self.get(**kw)
        with self.assertRaises(PermissionError):
            self.put(path=".env")
        with self.assertRaises(ValueError):
            self.cache.get("owner/repo","HEAD","src/a.py",scope_id="session",authorized=True)

    def test_lru_byte_and_entry_limits_and_clear(self):
        self.put("a",b"1234")
        self.put("b",b"56")
        self.get("a")
        self.put("c",b"7")
        self.assertIsNone(self.get("b"))
        self.assertEqual(self.cache.stats(scope_id="session",authorized=True),
                         {"entries":2,"bytes":5})
        self.assertFalse(self.put("too-large",b"123456789"))
        self.assertIsNotNone(self.get("a"))
        self.cache.clear(scope_id="session",authorized=True)
        self.assertIsNone(self.get("a"))
        self.assertEqual(self.cache.stats(scope_id="session",authorized=True),
                         {"entries":0,"bytes":0})

    def test_empty_blob_is_bounded_by_entry_count(self):
        self.put("a",b"")
        self.put("b",b"")
        self.put("c",b"")
        self.assertIsNone(self.get("a"))
        self.assertEqual(self.cache.stats(scope_id="session",authorized=True),
                         {"entries":2,"bytes":0})

    def test_verified_hit_requires_exact_tree_digest_and_size(self):
        self.put()
        args=dict(scope_id="session",authorized=True,expected_blob_sha=git_blob_sha(b"abc"),expected_size=3)
        self.assertEqual(self.cache.get_verified("owner/repo",SHA,"src/a.py",**args)[1],b"abc")
        for changes in ({"expected_size":4},{"expected_blob_sha":"b"*40}):
            with self.subTest(changes=changes),self.assertRaisesRegex(ValueError,"tree identity"):
                self.cache.get_verified("owner/repo",SHA,"src/a.py",**{**args,**changes})

    def test_explicit_repository_and_prefix_scope_preserves_path_boundaries(self):
        self.cache=ImmutableReadCache(scope_id="session",repository="Owner/Repo",prefixes=["src"])
        self.assertTrue(self.put())
        self.assertIsNotNone(self.get())
        for path in ("src-other/a.py","README.md"):
            with self.subTest(path=path),self.assertRaises(PermissionError):
                self.put(path=path)
        with self.assertRaises(PermissionError):
            self.cache.get("other/repo",SHA,"src/a.py",scope_id="session",authorized=True)
        for prefixes in (["src","src"],[".env"],"src"):
            with self.subTest(prefixes=prefixes),self.assertRaises(ValueError):
                ImmutableReadCache(scope_id="session",prefixes=prefixes)

    def test_scope_identity_rejects_nonprintable_characters(self):
        for scope in ("session\nother","session\x00","session\u200b"):
            with self.subTest(scope=scope),self.assertRaises(ValueError):
                ImmutableReadCache(scope_id=scope)
        self.assertEqual(ImmutableReadCache(scope_id="sesja-ą").stats(
            scope_id="sesja-ą",authorized=True),{"entries":0,"bytes":0})
