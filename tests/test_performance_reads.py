import unittest
from autopilot.performance_reads import plan_reads

def req(path="a.py", commit="a"*40, repository="owner/repo"):
    return dict(repository=repository,commit=commit,path=path)

class ReadOptimizationTests(unittest.TestCase):
    def test_batch_dedup_uses_full_identity(self):
        plan = plan_reads([req(),req(repository="OWNER/REPO"),req("b.py"),
                           req(commit="b"*40)],authorized=True,scope_id="scope",max_batch=2)
        self.assertEqual((plan["requested"],plan["unique"],plan["deduplicated"]),(4,3,1))
        self.assertEqual([len(x) for x in plan["batches"]],[2,1])

    def test_mutable_or_secret_requests_denied(self):
        for row in (req(commit="HEAD"),req(".env"),{"kind":"CI"}):
            with self.subTest(row=row), self.assertRaises((ValueError,PermissionError)):
                plan_reads([row],authorized=True,scope_id="scope")
        with self.assertRaises(PermissionError):
            plan_reads([req()],authorized=False,scope_id="scope")


    def test_cache_integrity_scope_and_eviction(self):
        from autopilot.performance_reads import ImmutableReadCache,git_blob_sha
        cache=ImmutableReadCache("scope",max_bytes=3,max_entries=2)
        args=dict(authorized=True,scope_id="scope")
        a=("owner/repo","a"*40,"a.py")
        b=("owner/repo","a"*40,"b.py")
        sha=git_blob_sha(b"aa")
        self.assertTrue(cache.put(*a,b"aa",blob_sha=sha,complete=True,**args))
        self.assertEqual(cache.get(*a,blob_sha=sha,**args),b"aa")
        with self.assertRaises(PermissionError):
            cache.get(*a,blob_sha=sha,authorized=True,scope_id="other")
        with self.assertRaises(ValueError):
            cache.put(*a,b"ab",blob_sha=sha,complete=True,**args)
        cache.put(*b,b"aa",blob_sha=sha,complete=True,**args)
        self.assertIsNone(cache.get(*a,blob_sha=sha,**args))
        cache.clear()
        self.assertIsNone(cache.get(*b,blob_sha=sha,**args))


    def test_context_dedup_retains_all_paths_and_never_truncates(self):
        from autopilot.performance_reads import deduplicate_context,git_blob_sha
        rows=[{**req(p),"blobSha":git_blob_sha(b"same"),"data":b"same","complete":True}
              for p in ("a.py","b.py")]
        result=deduplicate_context(rows,authorized=True,scope_id="s",budget_bytes=4)
        self.assertEqual(result["usedBytes"],4)
        self.assertEqual(result["sources"][0]["paths"],["a.py","b.py"])
        self.assertFalse(deduplicate_context(rows,authorized=True,scope_id="s",budget_bytes=3)["ready"])
        with self.assertRaises(ValueError):
            deduplicate_context([rows[0],dict(rows[1],commit="b"*40)],
                                authorized=True,scope_id="s",budget_bytes=8)


    def test_cache_optional_repository_and_prefix_boundary(self):
        from autopilot.performance_reads import ImmutableReadCache,git_blob_sha
        cache=ImmutableReadCache("scope",repository="owner/repo",prefixes=["src"])
        args=dict(authorized=True,scope_id="scope",blob_sha=git_blob_sha(b"a"))
        cache.put("OWNER/REPO","a"*40,"src/a",b"a",complete=True,**args)
        for repo,path in (("other/repo","src/a"),("owner/repo","src2/a")):
            with self.subTest(repo=repo,path=path),self.assertRaises(PermissionError):
                cache.get(repo,"a"*40,path,**args)


    def test_cache_miss_does_not_accept_unverified_blob_identity(self):
        from autopilot.performance_reads import ImmutableReadCache
        cache=ImmutableReadCache("scope")
        with self.assertRaises(ValueError):
            cache.get("owner/repo","a"*40,"a",blob_sha="HEAD",authorized=True,scope_id="scope")


    def test_context_required_paths_and_path_budget(self):
        from autopilot.performance_reads import deduplicate_context,git_blob_sha
        row={**req(),"blobSha":git_blob_sha(b"x"),"data":b"x","complete":True}
        args=dict(authorized=True,scope_id="s",budget_bytes=10)
        self.assertEqual(deduplicate_context([row],required_paths=["missing"],**args)["reason"],
                         "MISSING_REQUIRED")
        self.assertTrue(deduplicate_context([row],required_paths=["a.py"],**args)["ready"])
        with self.assertRaises(ValueError):
            deduplicate_context([row],max_paths=0,**args)
