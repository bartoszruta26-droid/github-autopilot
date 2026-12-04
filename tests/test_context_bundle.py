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
