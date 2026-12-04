"""The same provider hold applies across the GitHub portfolio."""
import unittest
from autopilot.multi_repo import select_next
from autopilot.portfolio_budget import start_portfolio, plan_portfolio, reserve_start

SHA="a"*40
START="2026-12-04T19:00:00Z"
NOW="2026-12-04T19:01:00Z"
END="2026-12-04T19:02:00Z"

def project(repo,priority,state="READY",hold=False):
    cp={"repository":repo,"branch":"main","head":SHA,
        "tasks":[{"id":"one","state":state,"dependsOn":[],"acceptance":["check"],
                  "evidence":[],"operationKey":repo+"-op","attempts":0}]}
    if hold: cp["retryAfter"]={"observedAt":START,"notBefore":END,"evidenceId":"observed-429"}
    return {"repository":repo,"branch":"main","priority":priority,"checkpoint":cp}

class PortfolioRetryHoldTests(unittest.TestCase):
    def test_missing_clock_must_not_request_another_repo_head(self):
        projects=[project("o/a",100),project("o/b",1,hold=True)]
        self.assertEqual(select_next(projects)["action"],"OBSERVE_CLOCK")
    def test_hold_applies_to_every_repo_and_recovery(self):
        for state in ("READY","ACTIVE","VERIFY"):
            projects=[project("o/a",100,state),project("o/b",1,hold=True)]
            for heads in ({},{"o/a":SHA,"o/b":SHA},{"o/a":"b"*40}):
                self.assertEqual(select_next(projects,observed_heads=heads,
                                             observed_at=NOW)["action"],"WAIT_RETRY_AFTER")
    def test_clock_regression_and_expiry(self):
        projects=[project("o/a",100,"ACTIVE"),project("o/b",1,hold=True)]
        heads={"o/a":SHA,"o/b":SHA}
        self.assertEqual(select_next(projects,observed_heads=heads,
            observed_at="2026-12-04T18:59:59Z")["action"],"CLOCK_REGRESSED")
        self.assertEqual(select_next(projects,observed_heads=heads,observed_at=END)["action"],
                         "RECONCILE_ACTIVE")
    def test_budget_reservation_does_not_bypass_hold(self):
        projects=[project("o/a",100),project("o/b",1,hold=True)]
        s=start_portfolio(projects,START,minutes=5,max_starts=3,reserve_seconds=10)
        kw=dict(observed_at=NOW,observed_heads={"o/a":SHA,"o/b":SHA},
                estimates={"o/a#one":15,"o/b#one":15})
        r=plan_portfolio(s,projects,**kw)
        self.assertEqual(r["action"],"WAIT_RETRY_AFTER")
        self.assertEqual(r["remainingStarts"],3)
        with self.assertRaises(ValueError):
            reserve_start(s,projects,expected_revision=0,repository="o/a",task_id="one",**kw)
        self.assertEqual(s["reservations"],[])
        kw["observed_at"]=END
        self.assertEqual(plan_portfolio(s,projects,**kw)["action"],"EXECUTE")
