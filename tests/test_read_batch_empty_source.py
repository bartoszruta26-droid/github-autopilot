"""An empty source file costs a read slot and still requires a receipt."""
import unittest

from autopilot.immutable_cache import git_blob_sha
from autopilot.read_batch import plan_reads, reconcile_reads


def request(key, data, required):
    return {"requestId":key,"repository":"example/repo","head":"a"*40,"path":f"docs/{key}.txt",
            "blobSha":git_blob_sha(data),"size":len(data),"required":required}


class EmptySourceReadBudgetTest(unittest.TestCase):
    def test_zero_bytes_do_not_create_read_slots_or_verified_evidence(self):
        required=request("required",b"",True)
        optional=request("optional",b"",False)
        nonempty=request("nonempty",b"x",False)
        rows=[nonempty,optional,required]

        blocked=plan_reads(rows,max_reads=0,max_bytes=0,authorized=True)
        self.assertFalse(blocked["ready"])
        self.assertEqual(blocked["reads"],[])

        plan=plan_reads(rows,max_reads=1,max_bytes=0,authorized=True)
        self.assertTrue(plan["ready"])
        self.assertEqual(plan["plannedBytes"],0)
        self.assertEqual([x["requestIds"] for x in plan["reads"]],[["required"]])
        missing=reconcile_reads(plan,[],authorized=True)
        self.assertFalse(missing["complete"])
        self.assertEqual(missing["missingPaths"],["docs/required.txt"])
        self.assertEqual(missing["verifiedRequestIds"],[])

        observed={"repository":required["repository"],"path":required["path"],
                  "head":required["head"],"data":b"","complete":True,"regular":True,
                  "evidenceRef":"synthetic-empty-file-receipt"}
        result=reconcile_reads(plan,[observed],authorized=True)
        self.assertTrue(result["complete"])
        self.assertFalse(result["allRequestedComplete"])
        self.assertEqual(result["verifiedRequestIds"],["required"])
        self.assertEqual(result["deferredRequestIds"],["nonempty","optional"])
