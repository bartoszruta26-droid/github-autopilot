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

    def test_rebuild_rejects_type_coercion_in_exact_receipt(self):
        cp = checkpoint()
        args = dict(scope_id="private", authorized=True, observed_head=SHA)
        for key, value in (("checkpointRevision", 3.0),
                           ("fullCheckpointRequiredForWrite", 1),
                           ("omittedCount", 2.0)):
            with self.subTest(key=key):
                view = self.view(cp)
                view[key] = value
                with self.assertRaises(ValueError):
                    verify_compact_context(view, cp, **args)
        view = self.view(cp)
        view["retained"][0]["attempts"] = False
        with self.assertRaises(ValueError):
            verify_compact_context(view, cp, **args)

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


    def profiled_checkpoint(self):
        from autopilot.profile_pass import plan_profile_pass
        cp = checkpoint()
        cp["tasks"][2]["dependsOn"] = []
        # Generic queue order prefers b; the active version's frozen window
        # is deliberately c. The compact view cannot substitute for selection.
        roadmap = [("v1", "w", "a"), ("v2", "w", "c"), ("v3", "w", "b")]
        decision = plan_profile_pass(cp, roadmap=roadmap, repair_ids=[],
            pass_number=2, observed_head=SHA, observed_at="2026-12-05T16:00:01Z")
        self.assertEqual(decision["taskId"], "c")
        cp["profilePass"] = {"passNumber":2, "passWindow":decision["passWindow"],
                             "commitCounts":{}}
        return cp

    def test_profile_window_retained_without_generic_execution_claim(self):
        cp = self.profiled_checkpoint()
        now = "2026-12-05T16:00:01Z"
        view = self.view(cp, observed_at=now)
        self.assertEqual(view["decision"], {"action":"RESELECT_PROFILE","taskId":None})
        self.assertEqual(view["profilePass"], cp["profilePass"])
        self.assertEqual(view["profilePass"]["passWindow"]["taskIds"], ["c"])
        self.assertEqual(view["retained"], [])
        self.assertEqual(view["clockObservation"]["state"], "RUNNING")
        args = dict(scope_id="private", authorized=True, observed_head=SHA, observed_at=now)
        self.assertEqual(verify_compact_context(view, cp, **args), view["decision"])
        view["profilePass"]["commitCounts"]["c"] = 1
        self.assertEqual(cp["profilePass"]["commitCounts"], {})
        with self.assertRaises(ValueError):
            verify_compact_context(view, cp, **args)

    def test_profile_clock_gates_preserve_original_budget(self):
        cp = self.profiled_checkpoint()
        for now, expected in ((None, "OBSERVE_CLOCK"),
                              ("2026-12-05T15:59:59Z", "CLOCK_REGRESSED"),
                              ("2026-12-05T16:32:00Z", "TIME_END")):
            with self.subTest(expected=expected):
                view = self.view(cp, observed_at=now)
                self.assertEqual(view["decision"]["action"], expected)
                self.assertEqual(view["timeBudget"], cp["timeBudget"])
                self.assertEqual(view["profilePass"], cp["profilePass"])

    def test_retry_after_retained_and_checked_before_profile_selection(self):
        from autopilot.time_budget import make_retry_after
        cp = self.profiled_checkpoint()
        cp["retryAfter"] = make_retry_after("2026-12-05T16:00:01Z", 60, "receipt")
        waiting = self.view(cp, observed_at="2026-12-05T16:00:10Z")
        self.assertEqual(waiting["decision"]["action"], "WAIT_RETRY_AFTER")
        self.assertEqual(waiting["retryAfter"], cp["retryAfter"])
        elapsed = self.view(cp, observed_at="2026-12-05T16:01:01Z")
        self.assertEqual(elapsed["decision"]["action"], "RESELECT_PROFILE")
        self.assertEqual(elapsed["retryAfter"], cp["retryAfter"])

    def test_active_obligation_remains_visible_under_clock_gate(self):
        cp = self.profiled_checkpoint()
        cp["tasks"][2]["state"] = "ACTIVE"
        view = self.view(cp)
        self.assertEqual(view["decision"]["action"], "OBSERVE_CLOCK")
        self.assertEqual(view["retained"], [cp["tasks"][2]])
        self.assertEqual(self.view(cp, observed_at="2026-12-05T16:00:01Z")["decision"],
                         {"action":"RECONCILE_ACTIVE","taskId":"c"})
