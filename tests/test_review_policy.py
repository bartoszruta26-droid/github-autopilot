import unittest
from autopilot.review_policy import review_plan

class ReviewPolicyTests(unittest.TestCase):
    def plan(self, **kw):
        return review_plan(**dict(dict(mutation=False, reversible=True,
            public_contract=False, multi_module=False, uncertainty="LOW",
            remaining_seconds=180, minimum_seconds=10, authorized=True), **kw))
    def test_read(self):
        self.assertEqual(len(self.plan()["stages"]), 1)
    def test_mutation(self):
        self.assertEqual(len(self.plan(mutation=True)["stages"]), 2)
    def test_multiple_modules(self):
        self.assertEqual(len(self.plan(multi_module=True)["stages"]), 3)
    def test_irreversible(self):
        self.assertEqual(len(self.plan(mutation=True,reversible=False)["stages"]), 4)
    def test_budget_does_not_reduce_gates(self):
        p = self.plan(public_contract=True,remaining_seconds=39)
        self.assertEqual(p["nextAction"],"DEFER")
        self.assertEqual(len(p["stages"]),4)
    def test_authorization(self):
        self.assertEqual(self.plan(authorized=False)["nextAction"],"REVIEW_AUTHORIZATION")
        self.assertFalse(self.plan(mutation=True)["mutationAuthorized"])
    def test_invalid(self):
        with self.assertRaises(ValueError):
            self.plan(minimum_seconds=0)
        with self.assertRaises(ValueError):
            self.plan(mutation=1)

    def test_adapter_tracks_canonical_policy_without_second_decision(self):
        from itertools import product
        from autopilot.adaptive_review import select_review
        for mutation,reversible,public,multi,authorized in product((False,True),repeat=5):
            for uncertainty,seconds in product(("LOW","MEDIUM","HIGH"),(0,29,30,40)):
                with self.subTest(mutation=mutation,reversible=reversible,public=public,
                                  multi=multi,authorized=authorized,uncertainty=uncertainty,seconds=seconds):
                    result=self.plan(mutation=mutation,reversible=reversible,public_contract=public,
                                     multi_module=multi,uncertainty=uncertainty,
                                     remaining_seconds=seconds,authorized=authorized)
                    canonical=select_review(read_only=not mutation,high_risk=False,
                        public_contract=public,cross_module=multi,uncertain=False,
                        reversible=reversible,authorized=authorized,required_checks=(),
                        available_seconds=seconds,minimum_stage_seconds=10,
                        uncertainty_level=uncertainty)
                    self.assertEqual(len(result["stages"]),len(canonical["stages"]))
                    self.assertEqual(result["minimumSeconds"],canonical["minimumSeconds"])
                    self.assertEqual(result["nextAction"],
                        {"PRESERVE_AND_RESUME":"DEFER"}.get(canonical["action"],canonical["action"]))
                    self.assertFalse(result["mutationAuthorized"])
                    self.assertIsNone(result["modelEffort"])
