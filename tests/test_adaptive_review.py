import unittest
from autopilot.adaptive_review import select_review


class AdaptiveReviewTests(unittest.TestCase):
    def plan(self,**kw):
        return select_review(**{"read_only":True,"high_risk":False,
            "public_contract":False,"cross_module":False,"uncertain":False,
            "reversible":True,"authorized":True,"required_checks":["CI"],
            "available_seconds":60,**kw})

    def test_low_risk_and_requested_depth(self):
        self.assertEqual(self.plan()["stages"],["EVIDENCE"])
        self.assertEqual(len(self.plan(requested_stages=3)["stages"]),3)

    def test_high_risk_never_loses_checks(self):
        r=self.plan(high_risk=True,requested_stages=1,available_seconds=0)
        self.assertEqual(len(r["stages"]),4)
        self.assertEqual(r["mandatoryChecks"],["CI"])
        self.assertEqual(r["action"],"PRESERVE_AND_RESUME")
        self.assertFalse(r["controlsModelEffort"])

    def test_public_contract_cross_module_and_permission(self):
        self.assertEqual(len(self.plan(public_contract=True)["stages"]),3)
        self.assertEqual(len(self.plan(cross_module=True,uncertain=True)["stages"]),4)
        self.assertEqual(self.plan(authorized=False)["action"],"REVIEW_AUTHORIZATION")
        self.assertEqual(self.plan(available_seconds=None)["action"],"OBSERVE_BUDGET")

    def test_budget_admission_preserves_review_depth_and_mandatory_checks(self):
        r=self.plan(high_risk=True,minimum_stage_seconds=10,available_seconds=39)
        self.assertEqual(r["action"],"PRESERVE_AND_RESUME")
        self.assertEqual(r["minimumSeconds"],40)
        self.assertEqual(len(r["stages"]),4)
        self.assertEqual(r["mandatoryChecks"],["CI"])
        self.assertEqual(self.plan(high_risk=True,minimum_stage_seconds=10,
                                   available_seconds=40)["action"],"REVIEW")

    def test_review_budget_never_grants_authority(self):
        r=self.plan(authorized=False,minimum_stage_seconds=10,available_seconds=0)
        self.assertEqual(r["action"],"REVIEW_AUTHORIZATION")
        self.assertEqual(self.plan(available_seconds=None,minimum_stage_seconds=10)["action"],
                         "OBSERVE_BUDGET")
        for value in (0,-1,True,1.5):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.plan(minimum_stage_seconds=value)

    def test_irreversible_or_public_contract_mutation_requires_edge_case_review(self):
        for flags in ({"reversible":False}, {"public_contract":True}):
            with self.subTest(flags=flags):
                result=self.plan(read_only=False,minimum_stage_seconds=10,
                                 available_seconds=39,**flags)
                self.assertEqual(len(result["stages"]),4)
                self.assertIn("EDGE_CASE_REVIEW",result["stages"])
                self.assertEqual(result["action"],"PRESERVE_AND_RESUME")
                self.assertEqual(result["minimumSeconds"],40)
                self.assertEqual(result["mandatoryChecks"],["CI"])
                self.assertEqual(self.plan(read_only=False,minimum_stage_seconds=10,
                                           available_seconds=40,**flags)["action"],"REVIEW")
                self.assertEqual(self.plan(read_only=False,authorized=False,**flags)["action"],
                                 "REVIEW_AUTHORIZATION")

    def test_reversible_low_risk_mutation_keeps_two_stages(self):
        self.assertEqual(self.plan(read_only=False)["stages"],["ANALYSIS","EVIDENCE"])

    def test_explicit_uncertainty_levels_recovered_from_pr201(self):
        for level, count in (("LOW",1),("MEDIUM",3),("HIGH",4)):
            with self.subTest(level=level):
                result=self.plan(uncertainty_level=level,minimum_stage_seconds=10,
                                 available_seconds=60)
                self.assertEqual(len(result["stages"]),count)
                self.assertEqual(result["minimumSeconds"],count*10)
                self.assertEqual(result["mandatoryChecks"],["CI"])
        self.assertEqual(self.plan(public_contract=True,uncertainty_level="LOW")["stages"],
                         ["DESIGN","INDEPENDENT_REVIEW","EDGE_CASE_REVIEW","EVIDENCE"])

    def test_explicit_uncertainty_never_weakens_existing_risk_or_authority(self):
        self.assertEqual(len(self.plan(uncertain=True,uncertainty_level="LOW",
                                       cross_module=True)["stages"]),4)
        self.assertEqual(self.plan(uncertainty_level="HIGH",minimum_stage_seconds=10,
                                   available_seconds=39)["action"],"PRESERVE_AND_RESUME")
        self.assertEqual(self.plan(uncertainty_level="HIGH",authorized=False)["action"],
                         "REVIEW_AUTHORIZATION")
        for value in ("UNKNOWN",True,1,[],{}):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.plan(uncertainty_level=value)
