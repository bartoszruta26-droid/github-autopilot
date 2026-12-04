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
