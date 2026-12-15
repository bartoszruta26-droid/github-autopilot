"""A verified receipt describes the batch, not its later cache contents."""
import unittest

from autopilot.immutable_cache import ImmutableReadCache, git_blob_sha
from autopilot.read_batch import execute_read_plan, plan_reads


class CacheFillEvictionTests(unittest.TestCase):
    def test_fill_cannot_erase_evidence_but_next_plan_checks_again(self):
        repo, head = "fixture/repo", "a" * 40
        scope = dict(scope_id="fixture", authorized=True)
        cache = ImmutableReadCache(scope_id="fixture", repository=repo,
                                   prefixes=["src"], max_entries=1, max_bytes=8)
        cached, new = b"old!", b"new!"
        cache.put(repo, head, "src/cached", data=cached, blob_sha=git_blob_sha(cached),
                  observed_size=4, complete=True, regular=True, **scope)
        rows = [dict(requestId=name, repository=repo, head=head,
                     path="src/" + name, blobSha=git_blob_sha(data),
                     size=len(data), required=True)
                for name, data in [("cached", cached), ("new", new)]]
        plan = plan_reads(rows, max_reads=1, max_bytes=4, cache=cache, **scope)
        self.assertEqual([x["path"] for x in plan["cacheHits"]], ["src/cached"])
        calls = []

        def observe(batch):
            calls.append([row["path"] for row in batch])
            return [dict(repository=repo, head=head, path="src/new", data=new,
                         complete=True, regular=True, evidenceRef="fixture-receipt")]

        verified = execute_read_plan(plan, fetch_batch=observe, cache=cache, **scope)
        self.assertTrue(verified["allRequestedComplete"])
        self.assertEqual(verified["verifiedRequestIds"], ["cached", "new"])
        self.assertEqual(calls, [["src/new"]])
        fresh = plan_reads(rows, max_reads=1, max_bytes=4, cache=cache, **scope)
        self.assertEqual([x["path"] for x in fresh["cacheHits"]], ["src/new"])
        self.assertEqual([x["path"] for x in fresh["reads"]], ["src/cached"])
