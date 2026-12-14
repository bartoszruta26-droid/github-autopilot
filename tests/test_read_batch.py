import unittest
from autopilot.read_batch import plan_reads

def request(request_id,**kw):
    return {"requestId":request_id,"repository":"Owner/Repo","head":"a"*40,
            "path":"src/a.py","blobSha":"b"*40,"size":4,"required":False,**kw}

class ReadBatchTests(unittest.TestCase):
    def plan(self,rows,**kw):
        return plan_reads(rows,**{"max_reads":2,"max_bytes":8,"authorized":True,**kw})

    def test_identical_reads_are_deduplicated_and_required_propagates(self):
        p=self.plan([request("a"),request("b",required=True)])
        self.assertEqual(len(p["reads"]),1)
        self.assertEqual(p["reads"][0]["requestIds"],["a","b"])
        self.assertTrue(p["reads"][0]["required"])
        self.assertEqual(p["plannedBytes"],4)

    def test_required_budget_blocks_entire_plan(self):
        p=self.plan([request("a",required=True),request("b",path="b",required=True)],max_reads=1)
        self.assertFalse(p["ready"])
        self.assertEqual(p["reads"],[])

    def test_conflicting_blob_or_size_is_not_deduplicated(self):
        for kw in ({"blobSha":"c"*40},{"size":5}):
            with self.subTest(kw=kw),self.assertRaisesRegex(ValueError,"Conflicting"):
                self.plan([request("a"),request("b",**kw)])

    def test_authorization_and_excluded_paths(self):
        with self.assertRaises(PermissionError):
            self.plan([request("a")],authorized=False)
        with self.assertRaises(PermissionError):
            self.plan([request("a",path=".env")])

    def test_verified_cache_hits_do_not_consume_remote_read_budget(self):
        from autopilot.immutable_cache import ImmutableReadCache,git_blob_sha
        cache=ImmutableReadCache(scope_id="session")
        digest=git_blob_sha(b"1234")
        cache.put("Owner/Repo","a"*40,"src/a.py",data=b"1234",blob_sha=digest,
                  observed_size=4,complete=True,regular=True,scope_id="session",authorized=True)
        a=request("a",required=True,blobSha=digest)
        p=self.plan([a],max_reads=0,max_bytes=0,cache=cache,scope_id="session")
        self.assertTrue(p["ready"])
        self.assertEqual(p["reads"],[])
        self.assertEqual(p["cacheHits"][0]["requestIds"],["a"])
        with self.assertRaises(PermissionError):
            self.plan([a],cache=cache,scope_id="foreign")

    def test_readback_requires_exact_complete_observations(self):
        from autopilot.read_batch import reconcile_reads
        from autopilot.immutable_cache import git_blob_sha
        p=self.plan([request("a",blobSha=git_blob_sha(b"1234")),request("b",blobSha=git_blob_sha(b"1234"))])
        item=dict(repository="Owner/Repo",head="a"*40,path="src/a.py",data=b"1234",
                  complete=True,regular=True,evidenceRef="proof")
        self.assertFalse(reconcile_reads(p,[],authorized=True)["complete"])
        self.assertEqual(reconcile_reads(p,[item],authorized=True)["verifiedRequestIds"],["a","b"])
        for bad in ([{**item,"data":b"4321"}],[item,item],[{**item,"complete":False}]):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                reconcile_reads(p,bad,authorized=True)

    def test_reconciliation_reuses_validated_selected_keys(self):
        from unittest.mock import patch
        from autopilot import read_batch
        from autopilot.immutable_cache import git_blob_sha
        digest = git_blob_sha(b"1234")
        plan = self.plan([request(key, path="src/" + key, blobSha=digest)
                          for key in ("a", "b", "c")])
        observed = [dict(repository="Owner/Repo", head="a"*40, path="src/"+key,
                         data=b"1234", complete=True, regular=True, evidenceRef="proof:"+key)
                    for key in ("a", "b")]
        with patch.object(read_batch, "immutable_read_key",
                          wraps=read_batch.immutable_read_key) as check:
            result = read_batch.reconcile_reads(plan, observed, authorized=True)
        self.assertEqual(result["verifiedRequestIds"], ["a", "b"])
        self.assertEqual(result["deferredRequestIds"], ["c"])
        self.assertTrue(result["complete"])
        self.assertFalse(result["allRequestedComplete"])
        # Two validations per admitted/deferred row, one per receipt.
        self.assertEqual(check.call_count, 8)

    def test_planned_cache_hit_is_rechecked_before_credit(self):
        from autopilot.immutable_cache import ImmutableReadCache,git_blob_sha
        from autopilot.read_batch import reconcile_reads
        cache=ImmutableReadCache(scope_id="session",max_entries=1)
        data=b"1234"
        digest=git_blob_sha(data)
        def put(path):
            cache.put("Owner/Repo","a"*40,path,data=data,blob_sha=digest,
                      observed_size=4,complete=True,regular=True,scope_id="session",authorized=True)
        put("src/a.py")
        plan=self.plan([request("a",required=True,blobSha=digest)],cache=cache,scope_id="session")
        kw=dict(cache=cache,scope_id="session",authorized=True)
        self.assertEqual(reconcile_reads(plan,[],**kw)["verifiedRequestIds"],["a"])
        self.assertFalse(reconcile_reads(plan,[],authorized=True)["complete"])
        put("other")
        self.assertFalse(reconcile_reads(plan,[],**kw)["complete"])

    def test_remote_and_cached_reconciliation_require_current_authorization(self):
        from autopilot.read_batch import reconcile_reads
        plan=self.plan([request("a")])
        for kw in ({},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(PermissionError):
                reconcile_reads(plan,[],**kw)
        with self.assertRaises(ValueError):
            reconcile_reads(plan,[],authorized=1)

    def test_deferred_optional_work_not_reported_as_complete_request_inventory(self):
        from autopilot.read_batch import reconcile_reads
        plan=self.plan([request("a")],max_reads=0)
        r=reconcile_reads(plan,[],authorized=True)
        self.assertTrue(r["complete"])
        self.assertFalse(r["allRequestedComplete"])
        self.assertEqual(r["deferredRequestIds"],["a"])
        plan["deferred"][0]["required"]=True
        with self.assertRaisesRegex(ValueError,"Required source"):
            reconcile_reads(plan,[],authorized=True)

    def test_reconciliation_rejects_duplicate_plan_identity_and_incorrect_budget(self):
        from autopilot.read_batch import reconcile_reads
        plan=self.plan([request("a")])
        for bad in ({**plan,"reads":plan["reads"]*2},
                    {**plan,"plannedBytes":0},
                    {**plan,"deferred":plan["reads"]}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                reconcile_reads(bad,[],authorized=True)

    def test_memoized_identity_reduces_repeated_validation_without_skipping_row_checks(self):
        from unittest.mock import patch
        from autopilot import read_batch
        rows=[request(str(i),required=i==4) for i in range(9)]
        with patch.object(read_batch,"immutable_read_key",wraps=read_batch.immutable_read_key) as check:
            result=self.plan(rows)
            self.assertEqual(check.call_count,2)
        baseline=read_batch._plan_reads(rows,max_reads=2,max_bytes=8,
                                         authorized=True,reuse_validation=False)
        self.assertEqual(result,baseline)
        for changes in ({"size":5},{"blobSha":"c"*40},{"required":1},
                        {"path":".env"},{"head":"HEAD"}):
            with self.subTest(changes=changes),self.assertRaises((ValueError,PermissionError)):
                self.plan(rows+[request("last",**changes)])
        with self.assertRaises(ValueError):
            self.plan(rows+[request("0")])

    def test_partition_selected_reads_preserves_identity_and_excludes_deferred(self):
        from autopilot import read_batch
        partition=getattr(read_batch,"partition_read_plan",None)
        self.assertTrue(callable(partition),"Bounded read partition is missing")
        rows=[request("a"),request("alias",repository="OWNER/REPO"),
              request("b",path="b",required=True),request("c",path="c"),
              request("d",path="d"),request("deferred",path="e")]
        plan=self.plan(rows,max_reads=4,max_bytes=16)
        grouped=partition(plan,max_batch=3,authorized=True)
        self.assertEqual([len(g) for g in grouped],[3,1])
        self.assertEqual([x for g in grouped for x in g],plan["reads"])
        self.assertEqual(grouped[0][1]["requestIds"],["a","alias"])
        self.assertEqual(plan["deferred"][0]["requestIds"],["deferred"])
        grouped[0][1]["requestIds"].append("foreign")
        self.assertNotIn("foreign",plan["reads"][1]["requestIds"])

    def test_partition_rejects_unauthorized_invalid_and_duplicate_plans(self):
        from autopilot import read_batch
        partition=getattr(read_batch,"partition_read_plan",None)
        self.assertTrue(callable(partition),"Bounded read partition is missing")
        plan=self.plan([request("a")])
        with self.assertRaises(PermissionError):
            partition(plan,max_batch=2,authorized=False)
        for size in (True,0,101):
            with self.subTest(size=size),self.assertRaises(ValueError):
                partition(plan,max_batch=size,authorized=True)
        for bad in ({**plan,"ready":False},{**plan,"reads":plan["reads"]*2},
                    {**plan,"deferred":plan["reads"]}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                partition(bad,max_batch=2,authorized=True)
        self.assertEqual(partition(self.plan([request("a")],max_reads=0),
                                   max_batch=2,authorized=True),[])

    def test_empty_plan_and_reconciliation_validate_cache_scope(self):
        from autopilot.immutable_cache import ImmutableReadCache
        from autopilot.read_batch import reconcile_reads
        cache=ImmutableReadCache(scope_id="session")
        plan=self.plan([],cache=cache,scope_id="session")
        self.assertTrue(plan["ready"])
        self.assertTrue(reconcile_reads(plan,[],cache=cache,
            scope_id="session",authorized=True)["allRequestedComplete"])
        for scope in (None,"other"):
            with self.subTest(scope=scope),self.assertRaises(PermissionError):
                self.plan([],cache=cache,scope_id=scope)
            with self.subTest(scope=scope),self.assertRaises(PermissionError):
                reconcile_reads(plan,[],cache=cache,scope_id=scope,authorized=True)

    def test_interleaved_required_and_optional_inventory_retains_stable_priority(self):
        rows = [request("optional-a", path="src/a"),
                request("required-b", path="src/b", required=True),
                request("optional-c", path="src/c"),
                request("promote-a", path="src/a", required=True),
                request("optional-d", path="src/d"),
                request("required-e", path="src/e", required=True)]
        result = self.plan(rows, max_reads=4, max_bytes=16)
        self.assertEqual([x["path"] for x in result["reads"]],
                         ["src/a", "src/b", "src/e", "src/c"])
        self.assertEqual(result["reads"][0]["requestIds"], ["optional-a", "promote-a"])
        self.assertEqual([x["path"] for x in result["deferred"]], ["src/d"])
        self.assertEqual(result["plannedBytes"], 16)
        blocked = self.plan(rows, max_reads=2, max_bytes=16)
        self.assertFalse(blocked["ready"])
        self.assertEqual(blocked["reads"], [])
        self.assertEqual([x["path"] for x in blocked["deferred"]],
                         ["src/a", "src/b", "src/c", "src/d", "src/e"])


class ReadExecutionTests(unittest.TestCase):
    def setUp(self):
        from autopilot.immutable_cache import ImmutableReadCache, git_blob_sha
        self.cache=ImmutableReadCache(scope_id="session", repository="owner/repo",
                                      prefixes=["src"])
        self.digest=git_blob_sha(b"1234")
        self.rows=[request(str(i),path="src/"+str(i),blobSha=self.digest,
                           required=True) for i in range(3)]
        self.calls=[]
    def plan(self, **kw):
        return plan_reads(self.rows, **{"max_reads":3,"max_bytes":12,
            "authorized":True,"cache":self.cache,"scope_id":"session",**kw})
    def fetch(self,batch):
        self.calls.append([item["path"] for item in batch])
        return [dict(repository=x["repository"],head=x["head"],path=x["path"],
            data=b"1234",complete=True,regular=True,evidenceRef="proof:"+x["path"])
            for x in batch]
    def run_plan(self,plan=None,**kw):
        from autopilot.read_batch import execute_read_plan
        return execute_read_plan(self.plan() if plan is None else plan,
            **{"fetch_batch":self.fetch,"authorized":True,"max_batch":2,
               "cache":self.cache,"scope_id":"session",**kw})
    def test_execution_and_warm_cache_reduce_callback_calls(self):
        cold=self.run_plan()
        self.assertEqual((cold["batchCalls"],cold["observedReads"]),(2,3))
        self.assertTrue(cold["allRequestedComplete"])
        self.assertEqual(cold["verifiedRequestIds"],["0","1","2"])
        warm=self.run_plan(self.plan(max_reads=0,max_bytes=0))
        self.assertEqual((warm["batchCalls"],warm["observedReads"]),(0,0))
        self.assertTrue(warm["allRequestedComplete"])
        self.assertEqual(len(self.calls),2)
    def test_missing_receipt_stops_next_partition(self):
        def partial(batch):
            return self.fetch(batch)[:1]
        r=self.run_plan(fetch_batch=partial)
        self.assertFalse(r["complete"])
        self.assertEqual(r["batchCalls"],1)
        self.assertEqual(r["verifiedRequestIds"],["0"])
        self.assertEqual(r["missingPaths"],["src/1","src/2"])
    def test_reordered_plan_dispatches_required_before_optional(self):
        self.rows[0]["required"] = False
        p = self.plan()
        p["reads"].reverse()  # A persisted plan may arrive in another order.
        # Move the optional source to the front explicitly.
        p["reads"].sort(key=lambda row: row["required"])
        def missing(batch):
            self.calls.append([item["path"] for item in batch])
            return []
        r = self.run_plan(p, fetch_batch=missing, max_batch=1)
        self.assertFalse(r["complete"])
        self.assertEqual(self.calls, [["src/2"]])
        self.assertEqual(r["batchCalls"], 1)
        self.assertEqual(r["verifiedRequestIds"], [])

    def test_foreign_scope_and_evicted_hit_stop_before_dispatch(self):
        with self.assertRaises(PermissionError):
            self.run_plan(scope_id="other")
        self.run_plan()
        p=self.plan()
        self.cache.clear(scope_id="session",authorized=True)
        self.calls.clear()
        with self.assertRaisesRegex(ValueError,"cache hit unavailable"):
            self.run_plan(p)
        self.assertEqual(self.calls,[])
    def test_callback_cannot_rebind_original_plan(self):
        p=self.plan()
        def mutate(batch):
            result=self.fetch(batch)
            p["reads"].clear()
            batch.clear()
            return result
        r=self.run_plan(p,fetch_batch=mutate)
        self.assertTrue(r["allRequestedComplete"])
        self.assertEqual(r["verifiedRequestIds"],["0","1","2"])
    def test_corrupt_batch_cannot_seed_cache_or_continue(self):
        def corrupt(batch):
            result=self.fetch(batch)
            result[0]["data"]=b"4321"
            return result
        with self.assertRaises(ValueError):
            self.run_plan(fetch_batch=corrupt)
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.cache.stats(scope_id="session",authorized=True)["entries"],0)


    def test_duplicate_evidence_across_partitions_stops_without_cache_write(self):
        def repeated(batch):
            result=self.fetch(batch)
            for row in result:
                row["evidenceRef"]="shared"
            return result
        with self.assertRaisesRegex(ValueError,"across partitions"):
            self.run_plan(fetch_batch=repeated,max_batch=1)
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.cache.stats(scope_id="session",authorized=True)["entries"],0)

    def test_invalidated_cache_hit_stops_before_next_partition(self):
        self.cache.put("owner/repo","a"*40,"src/0",data=b"1234",
            blob_sha=self.digest,observed_size=4,complete=True,regular=True,
            scope_id="session",authorized=True)
        p=self.plan()
        def invalidate(batch):
            result=self.fetch(batch)
            self.cache.clear(scope_id="session",authorized=True)
            return result
        with self.assertRaisesRegex(ValueError,"cache hit unavailable"):
            self.run_plan(p,fetch_batch=invalidate,max_batch=1)
        self.assertEqual(self.calls,[["src/1"]])

    def test_receipt_reconciliation_does_not_rescan_all_prior_batches(self):
        from unittest.mock import patch
        from autopilot import read_batch
        lengths=[]
        original=read_batch.reconcile_reads
        def count(plan,observations,**kwargs):
            lengths.append(len(observations))
            return original(plan,observations,**kwargs)
        with patch.object(read_batch,"reconcile_reads",side_effect=count):
            result=self.run_plan(max_batch=1)
        self.assertTrue(result["complete"])
        self.assertEqual(lengths,[0,0,1,1,1,3])
