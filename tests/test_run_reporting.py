import unittest
from copy import deepcopy
from autopilot.run_reporting import summarize_runs, mobile_summary, METRICS

SHA="a"*40
NEXT="b"*40
def task(key,state="READY",**kw):
    return dict(dict(id=key,state=state,dependsOn=[],acceptance=["review"],
                     evidence=["receipt"] if state=="DONE" else []),**kw)
def run(key="one",repo="owner/repo",**kw):
    before=dict(version=1,repository=repo,branch="dev",sessionId="session-"+key,
                head=SHA,checkpointRevision=0,tasks=[task(key)])
    after=dict(before,head=NEXT,checkpointRevision=1,tasks=[task(key,"DONE",operationKey="op-"+key)])
    return dict(dict(runId="run-"+key,baseline=before,checkpoint=after,observedHead=NEXT,
                     verifiedIds=[key],startedAt="2026-12-03T18:00:00Z",endedAt="2026-12-03T18:01:00Z",
                     termination="COMPLETE",terminationRef="reason:"+key,
                     metrics=dict.fromkeys(METRICS,1),observation="SYNTHETIC",evidenceRef="proof:"+key),**kw)

class ReportingTests(unittest.TestCase):
    def summary(self,*rows,**kw):
        return summarize_runs(rows,**dict(dict(authorized=True,observation="SYNTHETIC"),**kw))
    def test_counts_new_units_and_measured_duration(self):
        r=self.summary(run(),run("two"))
        self.assertEqual((r["runs"],r["verifiedUnits"],r["summedRunSeconds"]["total"]),(2,2,120))
        self.assertEqual(r["unitsPerRunHour"],60)

    def test_fractional_run_durations_are_summed_before_conversion_to_seconds(self):
        first = run(endedAt="2026-12-03T18:00:00.100000Z")
        second = run("two", startedAt="2026-12-03T18:00:00.100000Z",
                     endedAt="2026-12-03T18:00:00.300000Z")
        result = self.summary(first, second)
        self.assertEqual(result["summedRunSeconds"]["total"], 0.3)
        self.assertEqual(result["observedIntervals"]["coveredSeconds"], 0.3)
    def test_observed_interval_overlap_and_gaps(self):
        a = run(startedAt="2026-12-03T19:00:00+01:00",
                endedAt="2026-12-03T18:01:00Z")
        b = run("two", startedAt="2026-12-03T18:00:30Z",
                endedAt="2026-12-03T18:01:30Z")
        c = run("three", startedAt="2026-12-03T18:02:00Z",
                endedAt="2026-12-03T18:03:00Z")
        r = self.summary(c, a, b)
        self.assertEqual(r["summedRunSeconds"]["total"], 180)
        self.assertEqual(r["observedIntervals"], dict(windowSeconds=180,
            coveredSeconds=150, overlappingSeconds=30, observedRuns=3, totalRuns=3))
        self.assertIsNone(r["hostSpeedup"])

    def test_interval_coverage_nested_touching_and_empty(self):
        a = run()
        b = run("two", startedAt="2026-12-03T18:00:10Z",
                endedAt="2026-12-03T18:00:20Z")
        c = run("three", startedAt="2026-12-03T18:01:00Z",
                endedAt="2026-12-03T18:01:01Z")
        d = run("four", startedAt="2026-12-03T18:00:15Z",
                endedAt="2026-12-03T18:00:25Z")
        self.assertEqual(self.summary(a,b,c,d)["observedIntervals"],
            dict(windowSeconds=61, coveredSeconds=61, overlappingSeconds=15,
                 observedRuns=4, totalRuns=4))
        self.assertEqual(self.summary()["observedIntervals"],
            dict(windowSeconds=None, coveredSeconds=None, overlappingSeconds=None,
                 observedRuns=0, totalRuns=0))

    def test_interval_missing_clock_not_reported_as_zero(self):
        r = self.summary(run(), run("two", endedAt=None))
        self.assertEqual(r["observedIntervals"], dict(windowSeconds=None,
            coveredSeconds=None, overlappingSeconds=None, observedRuns=1, totalRuns=2))

    def test_serial_and_dst_fold_intervals(self):
        a = run(startedAt="2026-10-25T02:30:00+02:00",
                endedAt="2026-10-25T02:30:00+01:00")
        b = run("two", startedAt="2026-10-25T02:30:00+01:00",
                endedAt="2026-10-25T02:31:00+01:00")
        r = self.summary(a,b)
        self.assertEqual(r["observedIntervals"], dict(windowSeconds=3660,
            coveredSeconds=3660, overlappingSeconds=0, observedRuns=2, totalRuns=2))

    def test_no_raw_private_fields(self):
        r=str(self.summary(run()))
        for secret in ("owner/repo","session-one","op-one","proof:one",NEXT):
            self.assertNotIn(secret,r)
    def test_input_unchanged(self):
        a=run();before=deepcopy(a);self.summary(a);self.assertEqual(a,before)
    def test_unknown_counts_not_zero(self):
        a=run();a["metrics"]["reads"]=None
        r=self.summary(a,run("two"))
        self.assertEqual(r["metrics"]["reads"],dict(total=None,observedRuns=1,totalRuns=2))
    def test_unknown_duration_no_rate(self):
        r=self.summary(run(endedAt=None))
        self.assertIsNone(r["summedRunSeconds"]["total"]);self.assertIsNone(r["unitsPerRunHour"])
    def test_zero_time_no_rate(self):
        self.assertIsNone(self.summary(run(endedAt="2026-12-03T18:00:00Z"))["unitsPerRunHour"])
    def test_no_inferred_quota_or_speedup(self):
        r=self.summary(run())
        self.assertIsNone(r["quotaSavings"]);self.assertIsNone(r["hostSpeedup"])
    def test_empty_report_unknown_measurements(self):
        r=self.summary()
        self.assertEqual(r["verifiedUnits"],0);self.assertIsNone(r["metrics"]["reads"]["total"])
    def test_duplicate_run_or_receipt(self):
        a=run()
        for b in (run(),run("two",evidenceRef=a["evidenceRef"]),run("two",runId=a["runId"])):
            with self.subTest(b=b),self.assertRaises(ValueError): self.summary(a,b)
    def test_duplicate_logical_unit_across_sessions(self):
        a=run();b=run(runId="other",evidenceRef="other")
        for cp in (b["baseline"],b["checkpoint"]):cp.update(sessionId="other",branch="another")
        with self.assertRaises(ValueError): self.summary(a,b)
    def test_same_id_other_repository_allowed(self):
        a=run();b=run(repo="owner/other",runId="other",evidenceRef="other")
        self.assertEqual(self.summary(a,b)["verifiedUnits"],2)
    def test_duplicate_operation_across_task_ids(self):
        a=run();b=run("two");b["checkpoint"]["tasks"][0]["operationKey"]="op-one"
        with self.assertRaises(ValueError): self.summary(a,b)
    def test_preexisting_done_not_counted(self):
        a=run()
        a["baseline"]["tasks"].append(task("old","DONE"))
        a["checkpoint"]["tasks"].append(task("old","DONE"))
        self.assertEqual(self.summary(a)["verifiedUnits"],1)
        a["verifiedIds"].append("old")
        with self.assertRaises(ValueError):self.summary(a)
    def test_missing_verified_id_rejected(self):
        with self.assertRaises(ValueError):self.summary(run(verifiedIds=[]))
    def test_stale_head_rejected(self):
        with self.assertRaises(ValueError):self.summary(run(observedHead=SHA))
    def test_changed_revision_rejected(self):
        a=run();a["checkpoint"]["checkpointRevision"]=0
        with self.assertRaises(ValueError):self.summary(a)
    def test_false_complete_rejected(self):
        a=run();a["checkpoint"]["tasks"].append(task("next"))
        with self.assertRaises(ValueError):self.summary(a)
        a["termination"]="BATCH_END"
        self.assertEqual(self.summary(a)["verifiedUnits"],1)
    def test_mixed_observation_rejected(self):
        with self.assertRaises(ValueError):self.summary(run(observation="HOST"))
    def test_authorization_required(self):
        with self.assertRaises(PermissionError):self.summary(run(),authorized=1)
    def test_invalid_metric_or_clock(self):
        a=run();a["metrics"]["reads"]=True
        with self.assertRaises(ValueError):self.summary(a)
        with self.assertRaises(ValueError):self.summary(run(endedAt="2026-12-03T17:59:59Z"))
    def test_mobile_summary_keeps_unknown_and_termination(self):
        lines=mobile_summary([run(endedAt=None)],authorized=True,observation="SYNTHETIC")
        self.assertEqual(len(lines),3)
        self.assertIn("1 verified units",lines[0])
        self.assertIn("unknown",lines[1])
        self.assertIn("COMPLETE:1",lines[2])
    def test_mobile_summary_does_not_bypass_authorization(self):
        with self.assertRaises(PermissionError):
            mobile_summary([run()],authorized=False,observation="SYNTHETIC")

    def test_mobile_duration_preserves_fractional_seconds(self):
        for end, expected in (("18:00:00Z", "0"), ("18:01:00Z", "60"),
                              ("18:01:00.000001Z", "60.000001"),
                              ("18:01:00.250000Z", "60.25")):
            with self.subTest(end=end):
                lines = mobile_summary([run(endedAt="2026-12-03T" + end)],
                                       authorized=True, observation="SYNTHETIC")
                self.assertEqual(lines[1], f"Measured duration: {expected} s (sum of runs)")
    def test_run_identity_immutable(self):
        a=run();a["checkpoint"]["sessionId"]="changed"
        with self.assertRaises(ValueError):self.summary(a)

    def test_metric_aggregation_preserves_zero_partial_and_unknown_values(self):
        rows = [run(str(i)) for i in range(30)]
        for i, row in enumerate(rows):
            row["metrics"].update(reads=i, cacheHits=0, writes=None,
                                  retries=i if i % 2 else None,
                                  interventions=10**30, regressions=1)
        result = self.summary(*rows)["metrics"]
        for key in METRICS:
            known = [row["metrics"][key] for row in rows
                     if row["metrics"][key] is not None]
            self.assertEqual(result[key], dict(
                total=sum(known) if len(known) == len(rows) else None,
                observedRuns=len(known), totalRuns=len(rows)))
        self.assertEqual(result["cacheHits"]["total"], 0)
        self.assertEqual(result["writes"]["observedRuns"], 0)
        self.assertEqual(result["interventions"]["total"], 30 * 10**30)

    def test_mobile_summary_is_order_independent_and_does_not_echo_receipts(self):
        first = run("fixture-alpha", termination="USER_STOP",
                    terminationRef="private-stop-alpha", evidenceRef="private-evidence-alpha")
        second = run("fixture-beta", termination="BATCH_END",
                     startedAt="2026-12-03T19:00:00+01:00",
                     endedAt="2026-12-03T19:01:00+01:00",
                     terminationRef="private-stop-beta", evidenceRef="private-evidence-beta")
        expected = [
            "SYNTHETIC: 2 verified units / 2 runs",
            "Measured duration: 120 s (sum of runs)",
            "Termination: BATCH_END:1, USER_STOP:1",
        ]
        for rows in ([first, second], [second, first]):
            with self.subTest(order=[row["runId"] for row in rows]):
                self.assertEqual(mobile_summary(rows, authorized=True, observation="SYNTHETIC"),
                                 expected)
