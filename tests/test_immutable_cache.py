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
