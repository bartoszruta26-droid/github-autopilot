"""AP-035/059: diagnostics must not treat a bare DONE label as verified."""
import sqlite3
import unittest
import test_local_coordinator as fixtures

class CoordinatorDiagnosticsTests(unittest.TestCase):
    setUp=fixtures.ClaimLifecycleTests.setUp
    register=fixtures.ClaimLifecycleTests.register
    task_record=fixtures.ClaimLifecycleTests.task_record
    claim=fixtures.ClaimLifecycleTests.claim
    verifier=fixtures.ClaimLifecycleTests.verifier
    submit=fixtures.ClaimLifecycleTests.submit
    verify=fixtures.ClaimLifecycleTests.verify

    def graph(self):
        return self.store.wait_graph(self.register(),worker_id="worker-a",authorized=True)
    def dashboard(self):
        return self.store.dashboard(self.register(),worker_id="worker-a",authorized=True)
    def complete_pair(self):
        a=self.task_record()
        self.claim(a["taskKey"]);self.submit(a["taskKey"]);self.verify(a["taskKey"])
        b=self.task_record(task_id="next",operation_key="next",head="b"*40,
                           dependencies=[a["taskKey"]])
        return a["taskKey"],b["taskKey"]
    def test_graph_and_dashboard_agree_on_verified_dependency(self):
        a,b=self.complete_pair()
        self.assertEqual(self.graph()["edges"],{b:[]})
        self.assertEqual(self.dashboard()["verifiedResults"],1)
    def test_missing_receipt_remains_a_graph_blocker(self):
        a,b=self.complete_pair()
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE task_results SET evidence=NULL WHERE task=?",(a,))
        self.assertEqual(self.graph()["edges"],{b:[a]})
        self.assertEqual(self.dashboard()["verifiedResults"],0)
    def test_malformed_nonnull_receipt_never_counts_as_verified(self):
        a,b=self.complete_pair()
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE task_results SET evidence='invalid' WHERE task=?",(a,))
        self.assertEqual(self.dashboard()["states"]["DONE"],1)
        self.assertEqual(self.dashboard()["verifiedResults"],0)
        self.assertEqual(self.graph()["edges"],{b:[a]})
    def test_same_worker_verifier_cannot_count_as_independent(self):
        a,b=self.complete_pair()
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE task_results SET verifier=? WHERE task=?",(self.register(),a))
        self.assertEqual(self.dashboard()["verifiedResults"],0)
        self.assertEqual(self.graph()["edges"],{b:[a]})
