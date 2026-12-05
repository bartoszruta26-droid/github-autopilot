import unittest
from copy import deepcopy
from autopilot.context_compactor import compact_checkpoint, verify_compact_context
from autopilot.time_budget import start_budget

SHA = "a" * 40


def checkpoint():
    return {"version":1,"repository":"owner/repo","branch":"main","head":SHA,
            "sessionId":"session-1","checkpointRevision":3,
            "timeBudget":start_budget("2026-12-05T16:00:00Z",minutes=32),
            "tasks":[
                {"id":"a","state":"DONE","dependsOn":[],"acceptance":["criterion"],
                 "evidence":["verified"],"attempts":1,"operationKey":"key-a"},
                {"id":"b","state":"READY","dependsOn":["a"],"acceptance":["next criterion"],
                 "evidence":[],"attempts":0,"operationKey":"key-b"},
                {"id":"c","state":"READY","dependsOn":["b"],"acceptance":["later"],
                 "evidence":[]}]}


class CompactContextTests(unittest.TestCase):
    def view(self, cp, **kw):
        return compact_checkpoint(cp, **{"scope_id":"private","authorized":True,
                                         "observed_head":SHA,**kw})

    def test_exact_actionable_record_and_deadline(self):
        cp = checkpoint()
        before = deepcopy(cp)
        view = self.view(cp)
        self.assertEqual(view["retained"], [cp["tasks"][1]])
        self.assertEqual(view["omittedCount"], 2)
        self.assertEqual(view["timeBudget"], cp["timeBudget"])
        self.assertEqual(cp, before)
        self.assertEqual(view["decision"], {"action":"EXECUTE","taskId":"b"})
        self.assertTrue(view["fullCheckpointRequiredForWrite"])

    def test_active_and_verify_obligations_retained(self):
        cp = checkpoint()
        cp["tasks"][1]["state"] = "ACTIVE"
        view = self.view(cp)
        self.assertEqual(view["decision"]["action"], "RECONCILE_ACTIVE")
        self.assertEqual(view["retained"][0]["operationKey"],"key-b")
        cp["tasks"][1]["state"] = "VERIFY"
        self.assertEqual(self.view(cp)["decision"]["action"],"VERIFY_REMOTE")

    def test_rebuild_rejects_stale_or_tampered_view(self):
        cp = checkpoint()
        view = self.view(cp)
        args = dict(scope_id="private",authorized=True,observed_head=SHA)
        self.assertEqual(verify_compact_context(view,cp,**args),view["decision"])
        cp["tasks"][2]["acceptance"] = ["changed omitted criterion"]
        with self.assertRaises(ValueError):
            verify_compact_context(view,cp,**args)
        view = self.view(cp)
        view["retained"][0]["attempts"] = 2
        with self.assertRaises(ValueError):
            verify_compact_context(view,cp,**args)

    def test_scope_and_head_checks(self):
        cp = checkpoint()
        with self.assertRaises(PermissionError):
            self.view(cp,authorized=False)
        self.assertEqual(self.view(cp,observed_head=None)["decision"]["action"],"OBSERVE_HEAD")
        self.assertEqual(self.view(cp,observed_head="b"*40)["decision"]["action"],"RECONCILE_HEAD")
        view = self.view(cp)
        with self.assertRaises(ValueError):
            verify_compact_context(view,cp,scope_id="other",authorized=True,observed_head=SHA)

    def test_missing_budget_rejected(self):
        cp = checkpoint()
        del cp["timeBudget"]
        with self.assertRaises(ValueError):
            self.view(cp)
