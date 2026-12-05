import unittest
from autopilot.native_profile_policy import review_profile

class ProfilePolicyTests(unittest.TestCase):
    def test_gain(self):
        r=review_profile([100]*11,[80]*11,extra_build_seconds=1)
        self.assertEqual(r['decision'],'REPEAT_EXPERIMENT')
        self.assertEqual(r['breakEvenCallsEstimate'],50000000)
        self.assertIs(r['productionEnabled'],False)
    def test_tail_regression(self):
        self.assertEqual(review_profile([100]*11,[80]*10+[110],extra_build_seconds=0)['decision'],'KEEP_O3')
    def test_no_gain(self):
        self.assertIsNone(review_profile([100]*11,[110]*11,extra_build_seconds=0)['breakEvenCallsEstimate'])
    def test_threshold(self):
        self.assertEqual(review_profile([100]*11,[90]*10+[105],extra_build_seconds=0)['decision'],'REPEAT_EXPERIMENT')
    def test_bad_evidence(self):
        for b,c,cost in [([1]*10,[1]*10,0),([1]*11,[1]*12,0),([True]*11,[1]*11,0),([float('nan')]*11,[1]*11,0),([1]*11,[1]*11,-1)]:
            with self.assertRaises(ValueError): review_profile(b,c,extra_build_seconds=cost)
