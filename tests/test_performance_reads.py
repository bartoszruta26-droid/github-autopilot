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
