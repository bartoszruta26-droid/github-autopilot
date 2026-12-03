"""Mode routing is advisory, never a permission grant."""
import unittest
from autopilot.modes import mode_decision
SHA = "a"*40

class ModeTests(unittest.TestCase):
    def route(self, mode="AUTO", **kw):
        return mode_decision(mode, **{"write_authorized":True, "scope_confirmed":True,
            "planned_head":SHA, "observed_head":SHA, "plan_ready":True,
            "design_required":False, "design_ready":False, **kw})

    def test_explicit_read_only_modes_never_write(self):
        for mode in ("ASK","PLAN","ARCHITECT"):
            with self.subTest(mode=mode):
                p=self.route(mode)
                self.assertEqual(p["mode"],mode)
                self.assertFalse(p["writeReady"])

    def test_auto_starts_with_plan(self):
        self.assertEqual(self.route(plan_ready=False)["mode"],"PLAN")

    def test_auto_design_gate(self):
        p=self.route(design_required=True)
        self.assertEqual(p["mode"],"ARCHITECT")
        self.assertFalse(p["writeReady"])

    def test_auto_continues_to_act(self):
        p=self.route(design_required=True,design_ready=True)
        self.assertEqual(p["mode"],"ACT")
        self.assertTrue(p["writeReady"])

    def test_no_write_authority(self):
        for mode in ("AUTO","ACT","EDIT"):
            p=self.route(mode,write_authorized=False)
            self.assertFalse(p["writeReady"])
            self.assertEqual(p["reason"],"WRITE_NOT_AUTHORIZED")

    def test_scope_unconfirmed(self):
        self.assertEqual(self.route("ACT",scope_confirmed=False)["reason"],"SCOPE_UNCONFIRMED")

    def test_head_changed_invalidates_plan(self):
        p=self.route("EDIT",observed_head="b"*40)
        self.assertEqual(p["mode"],"PLAN")
        self.assertFalse(p["writeReady"])
        self.assertEqual(p["reason"],"STALE_PLAN")

    def test_missing_head_no_write(self):
        self.assertEqual(self.route("ACT",observed_head=None)["reason"],"HEAD_UNCONFIRMED")

    def test_explicit_act_requires_plan(self):
        self.assertEqual(self.route("ACT",plan_ready=False)["mode"],"PLAN")

    def test_edit_preserves_intent_after_gates(self):
        self.assertEqual(self.route("EDIT")["mode"],"EDIT")
        self.assertTrue(self.route("EDIT")["writeReady"])

    def test_act_cannot_skip_design_gate(self):
        self.assertEqual(self.route("ACT",design_required=True)["mode"],"ARCHITECT")

    def test_invalid_input_rejected(self):
        for kw in ({"mode":"SHELL"},{"write_authorized":1},{"plan_ready":"yes"},
                   {"planned_head":"main"},{"observed_head":"bad"}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.route(**kw)

    def test_plan_not_ready_even_if_design_ready(self):
        self.assertEqual(self.route(design_required=True,design_ready=True,plan_ready=False)["mode"],"PLAN")

    def test_no_planned_head_means_no_write(self):
        self.assertFalse(self.route("EDIT",planned_head=None)["writeReady"])


    def test_required_platform_confirmation_blocks_mutation(self):
        for mode in ("AUTO","ACT","EDIT"):
            p=self.route(mode,platform_confirmation_required=True)
            self.assertFalse(p["writeReady"])
            self.assertEqual(p["reason"],"PLATFORM_CONFIRMATION_REQUIRED")

    def test_read_only_mode_ignores_confirmation_for_read(self):
        self.assertEqual(self.route("ASK",platform_confirmation_required=True)["reason"],"READ_ONLY_MODE")

    def test_confirmation_observation_must_be_boolean(self):
        with self.assertRaises(ValueError):
            self.route(platform_confirmation_required=1)
