import unittest
from autopilot.performance_gate import policy_digest,evaluate_gate


def policy(**kw):
    return {"minPairs":3,"minThroughputGain":0.1,"maxP95Slowdown":0.1,
            "minVerifiedUnits":2,**kw}


def observations():
    return [{"pair":str(i),"group":g,"head":"a"*40,"model":"model",
             "pluginVersion":"0.41" if g=="B" else None,"termination":"COMPLETE",
             "seconds":50 if g=="B" else 60,"reads":10,"writes":2,
             "verifiedUnits":2,"interventions":0,"regressions":0,
             "host":"TEST","protocol":"fixed-work","scope":"scope",
             "branch":f"branch/{i}/{g}","sessionId":f"session-{i}-{g}",
             "evidenceRef":f"evidence-{i}-{g}","observation":"HOST"}
            for i in range(3) for g in ("A","B")]


class PerformanceGateTests(unittest.TestCase):
    def evaluate(self, records, **kw):
        p=policy()
        return evaluate_gate(records,p,**{"expected_policy_digest":policy_digest(p),
                             "evidence_verified":True,"required_checks_passed":True,**kw})

    def test_complete_comparable_evidence_is_review_ready_not_release_permission(self):
        r=self.evaluate(observations())
        self.assertEqual(r["decision"],"REVIEW_READY")
        self.assertAlmostEqual(r["throughputGain"],0.2)

    def test_missing_evidence_and_synthetic_samples_cannot_pass(self):
        self.assertEqual(self.evaluate(observations(),evidence_verified=False)["decision"],"PARTIAL")
        self.assertEqual(self.evaluate([{**r,"observation":"SYNTHETIC"} for r in observations()])["decision"],"PARTIAL")
        self.assertEqual(self.evaluate(observations(),required_checks_passed=False)["decision"],"PARTIAL")

    def test_regression_and_reduced_work_fail_even_when_faster(self):
        rows=observations()
        rows[1].update(regressions=1,verifiedUnits=1,seconds=1)
        result=self.evaluate(rows)
        self.assertEqual(result["decision"],"NO_GO")
        self.assertIn("REGRESSION_OBSERVED",result["reasons"])
        self.assertIn("VERIFIED_WORK_REDUCED",result["reasons"])

    def test_out_of_range_integer_threshold_rejected(self):
        for key in ("minThroughputGain", "maxP95Slowdown"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                policy_digest(policy(**{key: 10**400}))

    def test_unrepresentable_relative_statistics_rejected(self):
        for durations in ((1e155, 1e-155), (1e-155, 1e155)):
            with self.subTest(durations=durations):
                rows = observations()
                for row in rows:
                    row["seconds"] = durations[row["group"] == "B"]
                with self.assertRaisesRegex(ValueError, "relative"):
                    self.evaluate(rows)

    def test_policy_must_be_frozen_and_valid(self):
        with self.assertRaisesRegex(ValueError,"changed"):
            self.evaluate(observations(),expected_policy_digest="0"*64)
        for p in (policy(minPairs=True),policy(minThroughputGain=float("inf")),policy(minVerifiedUnits=0)):
            with self.assertRaises(ValueError):
                policy_digest(p)
