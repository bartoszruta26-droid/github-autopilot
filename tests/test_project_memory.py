"""Project memory is scoped evidence, not a permission or instruction store."""
import unittest
from autopilot.project_memory import classify_memory, prepare_memory
A="a"*40
B="b"*40
C="c"*40
def record(key="M1",**kw):
    return {"id":key,"kind":"DECISION","summary":"Use an explicit interface",
        "repository":"owner/repo","branch":"dev","head":A,
        "sources":[{"path":"src/a.py","blobSha":B}],"visibility":"PUBLIC_SAFE",
        "verified":True,**kw}

class MemoryTests(unittest.TestCase):
    def classify(self,records,**kw):
        return classify_memory(records,**{"repository":"owner/repo","branch":"dev",
            "head":A,"observed_blobs":{"src/a.py":B},"authorized":True,**kw})
    def test_same_head_and_matching_blob(self):
        self.assertEqual(self.classify([record()])["usable"][0]["id"],"M1")
    def test_new_head_same_blob_requires_revalidation(self):
        self.assertEqual(self.classify([record()],head=C)["deferred"][0]["reason"],"STALE_HEAD")
    def test_changed_blob(self):
        self.assertEqual(self.classify([record()],observed_blobs={"src/a.py":C})["deferred"][0]["reason"],"SOURCE_CHANGED")
    def test_unknown_blob(self):
        self.assertEqual(self.classify([record()],observed_blobs={})["deferred"][0]["reason"],"SOURCE_UNOBSERVED")
    def test_repo_and_branch_separation(self):
        for kw in ({"repository":"other/repo"},{"branch":"other"}):
            self.assertEqual(self.classify([record(**kw)])["deferred"][0]["reason"],"OUTSIDE_SCOPE")
    def test_no_authority(self):
        p=self.classify([record()],authorized=False)
        self.assertEqual(p["usable"],[])
        self.assertEqual(p["deferred"][0]["reason"],"NOT_AUTHORIZED")
    def test_unverified_record(self):
        self.assertEqual(self.classify([record(verified=False)])["deferred"][0]["reason"],"UNVERIFIED")
    def test_duplicate_ids(self):
        with self.assertRaises(ValueError):
            self.classify([record(),record()])
    def test_no_secret_names(self):
        with self.assertRaises(ValueError):
            self.classify([record(sources=[{"path":".env","blobSha":B}])])
    def test_invalid_record(self):
        for kw in ({"head":"main"},{"verified":1},{"sources":[]},{"kind":"COMMAND"},
                   {"sources":[{"path":"../a","blobSha":B}]}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.classify([record(**kw)])
    def test_sorted_results(self):
        self.assertEqual(self.classify([record("B"),record("A")]),self.classify([record("A"),record("B")]))
    def test_no_mutation(self):
        row=record()
        p=self.classify([row])
        p["usable"][0]["sources"].clear()
        self.assertEqual(len(row["sources"]),1)
    def test_public_write_needs_review(self):
        p=prepare_memory([record()],authorized=True,destination_visibility="PUBLIC",privacy_reviewed=False)
        self.assertFalse(p["ready"])
    def test_private_record_not_public(self):
        p=prepare_memory([record(visibility="PRIVATE")],authorized=True,destination_visibility="PUBLIC",privacy_reviewed=True)
        self.assertFalse(p["ready"])
    def test_authorized_private_write(self):
        self.assertTrue(prepare_memory([record(visibility="PRIVATE")],authorized=True,
            destination_visibility="PRIVATE",privacy_reviewed=True)["ready"])
    def test_unverified_not_persisted_as_fact(self):
        self.assertFalse(prepare_memory([record(verified=False)],authorized=True,
            destination_visibility="PRIVATE",privacy_reviewed=True)["ready"])
    def test_no_write_authorization(self):
        self.assertFalse(prepare_memory([record()],authorized=False,
            destination_visibility="PRIVATE",privacy_reviewed=True)["ready"])


    def test_denied_or_foreign_record_id_is_not_disclosed(self):
        for args, row, reason in (({"authorized":False}, record("private-id",visibility="PRIVATE"), "NOT_AUTHORIZED"),
                                  ({}, record("private-id",repository="foreign/repo",visibility="PRIVATE"), "OUTSIDE_SCOPE")):
            with self.subTest(reason=reason):
                p=self.classify([row],**args)
                self.assertEqual(p["usable"],[])
                self.assertEqual(p["deferred"],[{"reason":reason}])
                self.assertNotIn("private-id",str(p))

    def test_memory_write_without_target_scope_is_not_ready(self):
        p=prepare_memory([record()],authorized=True,destination_visibility="PRIVATE",privacy_reviewed=True)
        self.assertFalse(p["ready"])
        self.assertIn("SCOPE_UNCONFIRMED",p["reasons"])

    def scoped_write(self, records, **kw):
        return prepare_memory(records,**{"authorized":True,"destination_visibility":"PRIVATE",
            "privacy_reviewed":True,"repository":"owner/repo","branch":"dev","head":A,
            "observed_blobs":{"src/a.py":B},**kw})

    def test_scoped_write_accepts_fresh_matching_evidence(self):
        p=self.scoped_write([record(visibility="PRIVATE")])
        self.assertTrue(p["ready"])
        self.assertEqual(len(p["records"]),1)

    def test_scoped_write_blocks_foreign_or_stale_records(self):
        for updates,reason in (({"repository":"other/repo"},"OUTSIDE_SCOPE"),
                               ({"branch":"other"},"OUTSIDE_SCOPE"),({"head":C},"STALE_HEAD")):
            with self.subTest(updates=updates):
                p=self.scoped_write([record(**updates)])
                self.assertFalse(p["ready"])
                self.assertIn(reason,p["reasons"])
                self.assertEqual(p["records"],[])

    def test_scoped_write_requires_fresh_blob_observation(self):
        for observed,reason in (({},"SOURCE_UNOBSERVED"),({"src/a.py":C},"SOURCE_CHANGED")):
            with self.subTest(observed=observed):
                p=self.scoped_write([record()],observed_blobs=observed)
                self.assertFalse(p["ready"])
                self.assertIn(reason,p["reasons"])

    def test_incomplete_scope_rejected(self):
        with self.assertRaises(ValueError):
            prepare_memory([record()],authorized=True,destination_visibility="PRIVATE",
                           privacy_reviewed=True,repository="owner/repo")
