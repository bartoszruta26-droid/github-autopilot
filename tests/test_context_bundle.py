import unittest
from autopilot.context import select_context
from autopilot.context_bundle import build_context_bundle
from autopilot.immutable_cache import git_blob_sha

SHA="a"*40
DATA=b"abc"

def plan():
    rows=[dict(path=p,head=SHA,blobSha=git_blob_sha(DATA),size=3,priority=1,required=p=="a")
          for p in ("a","b")]
    return select_context("Owner/Repo",SHA,rows,budget_bytes=6)

def observation(path,**kw):
    return {"repository":"Owner/Repo","head":SHA,"path":path,"data":DATA,
            "complete":True,"regular":True,**kw}

class ContextBundleTests(unittest.TestCase):
    def test_deduplicated_payload_retains_both_path_provenances(self):
        r=build_context_bundle(plan(),[observation("a"),observation("b")],authorized=True)
        self.assertEqual(r["payloadBytes"],3)
        self.assertEqual(r["duplicateBytesRemoved"],3)
        self.assertEqual([x["path"] for x in r["sources"]],["a","b"])
        self.assertEqual([x["payloadIndex"] for x in r["sources"]],[0,0])

    def test_required_missing_blocks_and_optional_missing_is_explicit(self):
        r=build_context_bundle(plan(),[observation("b")],authorized=True)
        self.assertFalse(r["ready"])
        self.assertEqual(r["payloads"],[])
        r=build_context_bundle(plan(),[observation("a")],authorized=True)
        self.assertTrue(r["ready"])
        self.assertEqual(r["missing"],["b"])

    def test_foreign_stale_or_incomplete_source_rejected(self):
        for kw in ({"repository":"other/repo"},{"head":"b"*40},{"complete":False},
                   {"data":b"xyz"},{"regular":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                build_context_bundle(plan(),[observation("a",**kw)],authorized=True)
        with self.assertRaises(PermissionError):
            build_context_bundle(plan(),[],authorized=False)


class CachedContextTests(unittest.TestCase):
    def setUp(self):
        from autopilot.immutable_cache import ImmutableReadCache
        self.cache = ImmutableReadCache(scope_id="session", repository="owner/repo")
        self.calls = []

    def fetch(self, repo, head, path):
        self.calls.append((repo, head, path))
        return observation(path)

    def load(self, selected=None, **kw):
        from autopilot.context_bundle import load_context_bundle
        return load_context_bundle(plan() if selected is None else selected,
            **{"cache":self.cache,"fetch":self.fetch,"scope_id":"session",
               "authorized":True,**kw})

    def test_second_load_reads_no_remote_sources(self):
        first = self.load()
        second = self.load()
        self.assertTrue(first["ready"])
        self.assertEqual((first["cacheHits"],first["fetchCalls"]),(0,2))
        self.assertEqual((second["cacheHits"],second["fetchCalls"]),(2,0))
        self.assertEqual(first["payloads"],second["payloads"])
        self.assertEqual(first["sources"],second["sources"])
        self.assertEqual(len(self.calls),2)

    def test_wrong_scope_denied_before_remote_reads(self):
        for kw in ({"scope_id":"other"},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(PermissionError):
                self.load(**kw)
        self.assertEqual(self.calls,[])

    def test_required_absence_never_becomes_ready(self):
        result = self.load(fetch=lambda repo,head,path: None)
        self.assertFalse(result["ready"])
        self.assertEqual(result["fetchCalls"],1)
        self.assertEqual(result["deferredPaths"],["b"])
        self.assertEqual(result["missing"],["a","b"])

    def test_wrong_source_cannot_pollute_cache(self):
        with self.assertRaises(ValueError):
            self.load(fetch=lambda repo,head,path: observation(path,data=b"bad"))
        self.assertEqual(self.cache.stats(scope_id="session",authorized=True)["entries"],0)

    def test_budget_and_duplicate_plan_rejected_before_fetch(self):
        p = plan()
        p["budgetBytes"] = 1
        with self.assertRaises(ValueError):
            self.load(p)
        p = plan()
        p["selected"].append(dict(p["selected"][0]))
        with self.assertRaises(ValueError):
            self.load(p)
        self.assertEqual(self.calls,[])

    def test_cache_hit_requires_current_tree_identity(self):
        self.load()
        p = plan()
        p["selected"][0]["blobSha"] = "b"*40
        with self.assertRaises(ValueError):
            self.load(p)
        self.assertEqual(len(self.calls),2)


    def test_transport_cannot_expand_or_rebind_validated_selection(self):
        selected = plan()
        def fetch(repo, head, path):
            self.calls.append(path)
            if path == "a":
                selected["selected"][1]["path"] = "foreign"
                selected["budgetBytes"] = 0
            return observation(path)
        result = self.load(selected, fetch=fetch)
        self.assertTrue(result["ready"])
        self.assertEqual(self.calls, ["a", "b"])
        self.assertEqual([x["path"] for x in result["sources"]], ["a", "b"])
        self.assertEqual(result["payloadBytes"], 3)

    def test_transport_reusing_observation_dict_cannot_rewrite_prior_read(self):
        shared = observation("a")
        def fetch(repo, head, path):
            shared["path"] = path
            return shared
        result = self.load(fetch=fetch)
        self.assertTrue(result["ready"])
        self.assertEqual([x["path"] for x in result["sources"]], ["a", "b"])
        self.assertEqual(result["fetchCalls"], 2)


    def test_required_sources_precede_optional_even_in_reordered_plan(self):
        p = plan()
        p["selected"].reverse()
        def fetch(repo, head, path):
            self.calls.append(path)
            return None if path == "a" else observation(path)
        result = self.load(p, fetch=fetch)
        self.assertEqual(self.calls, ["a"])
        self.assertFalse(result["ready"])
        self.assertEqual(result["deferredPaths"], ["b"])
        self.assertEqual(result["payloadBytes"], 0)

    def test_required_failure_defers_optional_cache_without_claiming_reuse(self):
        self.cache.put("owner/repo", SHA, "b", data=DATA, blob_sha=git_blob_sha(DATA),
                       observed_size=3, complete=True, regular=True, scope_id="session",
                       authorized=True)
        result = self.load(fetch=lambda *args: None)
        self.assertEqual((result["cacheHits"], result["fetchCalls"]), (0, 1))
        self.assertEqual(result["deferredPaths"], ["b"])
        self.assertFalse(result["ready"])

    def test_all_selected_paths_authorized_before_first_fetch(self):
        from autopilot.immutable_cache import ImmutableReadCache
        cache = ImmutableReadCache(scope_id="session", repository="owner/repo",
                                   prefixes=("a",))
        with self.assertRaises(PermissionError):
            self.load(cache=cache)
        self.assertEqual(self.calls, [])

    def test_invalid_budget_rejected_even_when_required_observation_missing(self):
        for invalid in (-1, True, None, "6"):
            p = plan()
            p["budgetBytes"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                build_context_bundle(p, [], authorized=True)


    def test_evicted_admitted_hit_is_refetched_not_counted_as_reuse(self):
        self.cache.put("owner/repo", SHA, "b", data=DATA, blob_sha=git_blob_sha(DATA),
                       observed_size=3, complete=True, regular=True, scope_id="session",
                       authorized=True)
        def fetch(repo, head, path):
            self.calls.append(path)
            if path == "a":
                self.cache.clear(scope_id="session", authorized=True)
            return observation(path)
        result = self.load(fetch=fetch)
        self.assertTrue(result["ready"])
        self.assertEqual(self.calls, ["a", "b"])
        self.assertEqual((result["cacheHits"], result["fetchCalls"]), (0, 2))

    def test_late_verified_hit_avoids_redundant_fetch(self):
        def fetch(repo, head, path):
            self.calls.append(path)
            if path == "a":
                self.cache.put(repo, head, "b", data=DATA, blob_sha=git_blob_sha(DATA),
                               observed_size=3, complete=True, regular=True,
                               scope_id="session", authorized=True)
            return observation(path)
        result = self.load(fetch=fetch)
        self.assertTrue(result["ready"])
        self.assertEqual(self.calls, ["a"])
        self.assertEqual((result["cacheHits"], result["fetchCalls"]), (1, 1))
        self.assertEqual([x["path"] for x in result["sources"]], ["a", "b"])

    def test_late_conflicting_hit_rejected_before_fetch(self):
        def fetch(repo, head, path):
            self.calls.append(path)
            if path == "a":
                self.cache.put(repo, head, "b", data=b"bad", blob_sha=git_blob_sha(b"bad"),
                               observed_size=3, complete=True, regular=True,
                               scope_id="session", authorized=True)
            return observation(path)
        with self.assertRaises(ValueError):
            self.load(fetch=fetch)
        self.assertEqual(self.calls, ["a"])

    def test_conflicting_replacement_is_rejected_before_use(self):
        self.cache.put("owner/repo", SHA, "b", data=DATA, blob_sha=git_blob_sha(DATA),
                       observed_size=3, complete=True, regular=True, scope_id="session",
                       authorized=True)
        def fetch(repo, head, path):
            self.calls.append(path)
            self.cache.clear(scope_id="session", authorized=True)
            self.cache.put(repo, head, "b", data=b"bad", blob_sha=git_blob_sha(b"bad"),
                           observed_size=3, complete=True, regular=True, scope_id="session",
                           authorized=True)
            return observation(path)
        with self.assertRaises(ValueError):
            self.load(fetch=fetch)
        self.assertEqual(self.calls, ["a"])
