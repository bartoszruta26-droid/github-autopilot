"""Exhaustive synthetic gate coverage; no host writes or permissions."""
import itertools
import unittest

from autopilot.modes import mode_decision

SHA = "a" * 40
OLD = "b" * 40
FLAGS = ("write_authorized", "scope_confirmed", "plan_ready",
         "design_required", "design_ready", "platform_confirmation_required")


class ModeGateMatrix(unittest.TestCase):
    def test_all_flags_and_head_combinations(self):
        # Independent truth table for the writeReady invariant.
        for mode, flags, planned, observed in itertools.product(
                ("AUTO", "ACT", "EDIT", "ASK", "PLAN", "ARCHITECT"),
                itertools.product((False, True), repeat=len(FLAGS)),
                (None, SHA, OLD), (None, SHA, OLD)):
            inputs = dict(zip(FLAGS, flags))
            expected = (mode in ("AUTO", "ACT", "EDIT")
                        and inputs["write_authorized"] and inputs["scope_confirmed"]
                        and planned is not None and planned == observed
                        and inputs["plan_ready"]
                        and (not inputs["design_required"] or inputs["design_ready"])
                        and not inputs["platform_confirmation_required"])
            with self.subTest(mode=mode, flags=flags, planned=planned, observed=observed):
                result = mode_decision(mode, planned_head=planned,
                                       observed_head=observed, **inputs)
                self.assertIs(result["writeReady"], expected)
                if expected:
                    self.assertEqual(result["mode"], "EDIT" if mode == "EDIT" else "ACT")

    def test_each_boolean_rejects_non_boolean_even_in_read_only_mode(self):
        for flag, value in itertools.product(FLAGS, (0, 1, None, "true", [])):
            with self.subTest(flag=flag, value=value), self.assertRaises(ValueError):
                mode_decision("ASK", **{flag: value})

    def test_bad_shas_rejected_independently_of_write_intent(self):
        for field, sha in itertools.product(("planned_head", "observed_head"),
                                          ("A" * 40, "a" * 39, "a" * 41, "main", True)):
            with self.subTest(field=field, sha=sha), self.assertRaises(ValueError):
                mode_decision("PLAN", **{field: sha})

    def test_gate_precedence_with_multiple_missing_prerequisites(self):
        self.assertEqual(mode_decision("ACT")["reason"], "WRITE_NOT_AUTHORIZED")
        self.assertEqual(mode_decision("ACT", write_authorized=True)["reason"],
                         "SCOPE_UNCONFIRMED")
        self.assertEqual(mode_decision("ACT", write_authorized=True,
                         scope_confirmed=True)["reason"], "HEAD_UNCONFIRMED")
        self.assertEqual(mode_decision("ACT", write_authorized=True,
                         scope_confirmed=True, planned_head=SHA, observed_head=OLD)
                         ["reason"], "STALE_PLAN")

    def test_platform_confirmation_never_grants_write_access(self):
        result = mode_decision("AUTO", write_authorized=False,
                               platform_confirmation_required=True)
        self.assertFalse(result["writeReady"])
        self.assertEqual(result["reason"], "WRITE_NOT_AUTHORIZED")
