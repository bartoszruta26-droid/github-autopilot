from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from autopilot.checkpoint import save_checkpoint_file, load_checkpoint_file
from autopilot.profile_loop import run_profile_loop, accept_verified_effect
from autopilot.runner import git
from autopilot.time_budget import start_budget

START="2026-12-05T12:00:00Z"


class ProfileLoopTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        self.wt=root/"repo"
        self.wt.mkdir()
        state=root/"state"
        state.mkdir(mode=0o700)
        self.path=state/"checkpoint.json"
        for args in (("init","-b","work"),("config","user.name","Test"),
                     ("config","user.email","test@example.invalid")):
            git(self.wt,*args)
        (self.wt/"README.md").write_text("initial")
        git(self.wt,"add","README.md")
        git(self.wt,"commit","-m","initial")
        self.base=git(self.wt,"rev-parse","HEAD")
        save_checkpoint_file({"repository":"o/r","branch":"work","head":self.base,
            "sessionId":"session","checkpointRevision":0,
            "timeBudget":start_budget(START,minutes=32),
            "tasks":[{"id":"a","state":"READY","dependsOn":[],"acceptance":["first"],"evidence":[]},
                     {"id":"b","state":"READY","dependsOn":["a"],"acceptance":["second"],"evidence":[]}]},
            self.path)
        self.calls=0

    def executor(self,prompt,cwd):
        self.calls+=1
        (cwd/"README.md").write_text(str(self.calls))
        return {"summary":"edit","changed":True}

    def receipt(self,cp,task):
        row=next(t for t in cp["tasks"] if t["id"]==task)
        # Independent fixture reads the actual repository, not executor summary.
        self.assertEqual(git(self.wt,"rev-parse","HEAD"),cp["head"])
        self.assertEqual(git(self.wt,"show","HEAD:README.md"),str(self.calls))
        return {"repository":cp["repository"],"branch":cp["branch"],"head":cp["head"],
                "revision":cp["checkpointRevision"],"sessionId":cp.get("sessionId"),
                "deadlineAt":cp["timeBudget"]["deadlineAt"],"taskId":task,
                "operationKey":row["operationKey"],"commitSha":row.get("commitSha"),
                "criteria":[{"criterion":c,"evidence":"fixture-read:"+task+":"+c} for c in row["acceptance"]]}

    def run_loop(self,**kw):
        return run_profile_loop(self.wt,"o/r",self.path,**{
            "roadmap":[("v1","w","a"),("v2","w","b")],"repair_ids":["a"],
            "clock":lambda:START,"execute":True,**kw})

    def test_two_units_across_passes_without_resetting_deadline(self):
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            result=self.run_loop(verify_effect=self.receipt,verification_authorized=True)
        self.assertEqual(result["status"],"COMPLETE")
        self.assertEqual(result["verifiedTaskIds"],["a","b"])
        self.assertEqual(self.calls,2)
        cp=load_checkpoint_file(self.path)
        self.assertTrue(all(t["state"]=="DONE" for t in cp["tasks"]))
        self.assertEqual(cp["timeBudget"]["deadlineAt"],start_budget(START,minutes=32)["deadlineAt"])

    def test_no_verifier_stops_at_verify_without_replaying(self):
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            self.assertEqual(self.run_loop()["nextAction"],"VERIFY_REMOTE")
            self.assertEqual(self.run_loop()["nextAction"],"VERIFY_REMOTE")
        self.assertEqual(self.calls,1)

    def test_invalid_receipt_cannot_accept_or_replay(self):
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            self.run_loop()
        cp=load_checkpoint_file(self.path)
        receipt=self.receipt(cp,"a")
        for change in ({"head":"f"*40},{"criteria":[]},{"operationKey":"other"},
                       {"revision":cp["checkpointRevision"]-1},{"sessionId":"other"},
                       {"deadlineAt":"2026-12-05T12:33:00Z"}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                accept_verified_effect(self.wt,"o/r",self.path,{**receipt,**change},
                    authorized=True,observed_at=START)
        self.assertEqual(load_checkpoint_file(self.path),cp)

    def test_plan_only_and_explicit_verifier_permission(self):
        with patch("autopilot.profile_runner.invoke") as invoked:
            self.assertEqual(self.run_loop(execute=False)["status"],"PLAN_ONLY")
            with self.assertRaises(ValueError):
                self.run_loop(verify_effect=self.receipt)
            invoked.assert_not_called()


    def test_real_loop_measurement_separates_units_and_verifier(self):
        from autopilot.operation_profiler import OperationProfiler
        profiler=OperationProfiler()
        emitted=[]
        def reporter(*args):
            emitted.append(args)
            return True
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            result=self.run_loop(verify_effect=self.receipt,verification_authorized=True,
                                 profiler=profiler,report=reporter)
        self.assertEqual(result["status"],"COMPLETE")
        metrics=result["localMeasurements"]
        self.assertFalse(metrics["hostEvidenceReady"])
        self.assertIsNotNone(metrics["firstLocalEmissionMs"])
        rows={r["operation"]:r for r in metrics["operations"]}
        self.assertEqual(rows["independent-verification"]["count"],2)
        self.assertEqual(rows["checkpoint-acceptance"]["count"],2)
        self.assertGreaterEqual(rows["profile-unit"]["count"],3)


    def test_unacknowledged_reporting_never_claims_local_emission(self):
        from autopilot.operation_profiler import OperationProfiler
        profiler=OperationProfiler()
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            result=self.run_loop(profiler=profiler,report=lambda *args:None)
        self.assertIsNone(result["localMeasurements"]["firstLocalEmissionMs"])

    def test_expired_preclaim_admission_retries_are_bounded(self):
        from types import SimpleNamespace
        ticks=iter((0,481,500,981,1000,1481))
        with patch("autopilot.profile_runner.time",SimpleNamespace(monotonic=ticks.__next__)), \
                patch("autopilot.profile_runner.invoke") as invoked:
            result=self.run_loop(max_steps=10)
            invoked.assert_not_called()
        self.assertEqual((result["status"],result["nextAction"],result["steps"]),
                         ("PENDING","REVIEW_ADMISSION",3))
        cp=load_checkpoint_file(self.path)
        self.assertTrue(all(t["state"]=="READY" and t.get("attempts",0)==0 for t in cp["tasks"]))
        self.assertEqual(cp["timeBudget"]["deadlineAt"],start_budget(START,minutes=32)["deadlineAt"])

    def test_retry_after_recorded_during_unit_defers_independent_verification(self):
        from autopilot.checkpoint import record_retry_after
        calls=[]
        def reporter(status,detail,when):
            if status=="OK" and "VERIFY, acceptance pending" in detail:
                cp=load_checkpoint_file(self.path)
                if "retryAfter" not in cp:
                    revision=cp["checkpointRevision"]
                    updated=record_retry_after(cp,observed_at=START,delay_seconds=60,
                        evidence_id="fixture-provider-429",expected_revision=revision)
                    save_checkpoint_file(updated,self.path,expected_revision=revision)
        def verify(cp,task):
            calls.append(task)
            return self.receipt(cp,task)
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            result=self.run_loop(verify_effect=verify,verification_authorized=True,report=reporter)
            self.assertEqual((result["status"],result["nextAction"]),("PENDING","WAIT_RETRY_AFTER"))
            self.assertEqual(calls,[])
            self.assertEqual(self.calls,1)
            cp=load_checkpoint_file(self.path)
            self.assertEqual(cp["tasks"][0]["state"],"VERIFY")
            deadline=cp["timeBudget"]["deadlineAt"]
            hold=cp["retryAfter"]
            result=self.run_loop(clock=lambda:"2026-12-05T12:01:00Z",
                verify_effect=verify,verification_authorized=True)
            self.assertEqual(result["status"],"COMPLETE")
            self.assertEqual(calls,["a","b"])
            self.assertEqual(self.calls,2)
            cp=load_checkpoint_file(self.path)
            self.assertEqual(cp["timeBudget"]["deadlineAt"],deadline)
            self.assertEqual(cp["retryAfter"],hold)

    def test_verifier_cannot_replace_directory_with_copied_checkpoint(self):
        import shutil
        backup=self.path.parent.with_name("original-state")
        def verify(cp,task):
            receipt=self.receipt(cp,task)
            self.path.parent.rename(backup)
            shutil.copytree(backup,self.path.parent)
            return receipt
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            with self.assertRaisesRegex(ValueError,"replaced"):
                self.run_loop(verify_effect=verify,verification_authorized=True)
        self.assertEqual(self.calls,1)
        original=load_checkpoint_file(backup/"checkpoint.json")
        self.assertEqual(original["tasks"][0]["state"],"VERIFY")
        self.assertEqual(load_checkpoint_file(self.path),original)

    def test_command_reentry_keeps_original_deadline_and_emits_fresh_start(self):
        from datetime import datetime, timedelta, timezone
        from autopilot import profile_loop
        command=getattr(profile_loop,"run_profile_command",None)
        self.assertTrue(callable(command),"Bounded command reentry is missing")
        emitted=[]
        ticks=[0]
        def clock():
            ticks[0]+=1
            return (datetime(2026,12,5,12,tzinfo=timezone.utc)+
                    timedelta(seconds=ticks[0])).isoformat()
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            result=command(self.wt,"o/r",self.path,
                roadmap=[("v1","w","a"),("v2","w","b")],repair_ids=["a"],
                clock=clock,execute=True,verify_effect=self.receipt,
                verification_authorized=True,max_steps=1,
                report=lambda *args:emitted.append(args))
        self.assertEqual(result["status"],"COMPLETE")
        self.assertEqual(result["verifiedTaskIds"],["a","b"])
        self.assertGreater(result["batches"],1)
        self.assertEqual(self.calls,2)
        cp=load_checkpoint_file(self.path)
        self.assertEqual(cp["timeBudget"]["deadlineAt"],start_budget(START,minutes=32)["deadlineAt"])
        starts=[when for status,detail,when in emitted if status=="PLAN" and
                detail.startswith("Command batch ")]
        self.assertEqual(len(starts),result["batches"])
        self.assertEqual(starts[0],"2026-12-05T12:00:01+00:00")
        self.assertEqual(starts,sorted(set(starts)))

    def test_command_reentry_stops_on_missing_clock_or_expired_budget(self):
        from autopilot import profile_loop
        command=getattr(profile_loop,"run_profile_command",None)
        self.assertTrue(callable(command),"Bounded command reentry is missing")
        for now,status in ((None,"OBSERVE_CLOCK"),
                           ("2026-12-05T11:59:59Z","CLOCK_REGRESSED"),
                           ("2026-12-05T12:32:00Z","TIME_END")):
            emitted=[]
            with self.subTest(now=now),patch("autopilot.profile_loop.run_profile_loop") as loop:
                result=command(self.wt,"o/r",self.path,
                    roadmap=[("v1","w","a")],repair_ids=["a"],
                    clock=lambda:now,execute=True,report=lambda *args:emitted.append(args))
                self.assertEqual(result["status"],status)
                loop.assert_not_called()
                self.assertTrue(emitted)
                self.assertEqual(emitted[0][2],None if status in
                                 ("OBSERVE_CLOCK","CLOCK_REGRESSED") else now)

    def test_command_measurements_cover_early_gate_and_first_emission(self):
        from autopilot.profile_loop import run_profile_command
        from autopilot.operation_profiler import OperationProfiler
        for now, expected_status in ((START, "PLAN_ONLY"),
                                     ("2026-12-05T12:32:00Z", "TIME_END")):
            for emitted in (True, False):
                with self.subTest(now=now, emitted=emitted):
                    ticks = [0]
                    profiler = OperationProfiler(clock_ns=lambda: ticks[0])
                    def report(*args):
                        ticks[0] += 5_000_000
                        return emitted
                    result = run_profile_command(self.wt, "o/r", self.path,
                        roadmap=[("v1", "w", "a"), ("v2", "w", "b")],
                        repair_ids=["a"], clock=lambda: now, execute=False,
                        report=report, profiler=profiler)
                    self.assertEqual(result["status"], expected_status)
                    metrics = result.get("localMeasurements")
                    self.assertIsNotNone(metrics)
                    self.assertEqual(metrics["firstLocalEmissionMs"],
                                     5 if emitted else None)
                    self.assertFalse(metrics["hostEvidenceReady"])

    def test_command_reentry_cannot_spin_on_unchanged_checkpoint(self):
        from autopilot import profile_loop
        command=getattr(profile_loop,"run_profile_command",None)
        self.assertTrue(callable(command),"Bounded command reentry is missing")
        with patch("autopilot.profile_loop.run_profile_loop",return_value={
                "status":"STEP_LIMIT","steps":1,"verifiedTaskIds":[]}) as loop:
            result=command(self.wt,"o/r",self.path,roadmap=[("v1","w","a")],
                repair_ids=["a"],clock=lambda:START,execute=True,max_steps=1)
        self.assertEqual(result["status"],"RECONCILE_REQUIRED")
        self.assertEqual(result["nextAction"],"REVIEW_PROGRESS")
        loop.assert_called_once()


    def test_command_terminal_clock_watermark_survives_restart(self):
        from autopilot.profile_loop import run_profile_command
        options=dict(roadmap=[("v1","w","a"),("v2","w","b")],
                     repair_ids=["a"],execute=True)
        deadline="2026-12-05T12:32:00Z"
        with patch("autopilot.profile_runner.invoke") as invoked:
            result=run_profile_command(self.wt,"o/r",self.path,
                                       clock=lambda:deadline,**options)
            self.assertEqual(result["status"],"TIME_END")
            cp=load_checkpoint_file(self.path)
            self.assertEqual(cp["timeBudget"]["lastObservedAt"],
                             "2026-12-05T12:32:00+00:00")
            self.assertEqual(cp["timeBudget"]["deadlineAt"],
                             start_budget(START,minutes=32)["deadlineAt"])
            result=run_profile_command(self.wt,"o/r",self.path,
                                       clock=lambda:START,**options)
            self.assertEqual(result["status"],"CLOCK_REGRESSED")
            invoked.assert_not_called()
        self.assertEqual(load_checkpoint_file(self.path),cp)
        self.assertTrue(all(t["state"]=="READY" for t in cp["tasks"]))


    def test_command_reentry_rejects_unconfirmed_batch_receipt(self):
        from autopilot.profile_loop import run_profile_command
        with patch("autopilot.profile_loop.run_profile_loop",return_value={
                "status":"COMPLETE","steps":1,"verifiedTaskIds":["a"]}) as loop:
            result=run_profile_command(self.wt,"o/r",self.path,
                roadmap=[("v1","w","a"),("v2","w","b")],repair_ids=["a"],
                clock=lambda:START,execute=True,max_steps=1)
        self.assertEqual((result["status"],result["nextAction"]),
                         ("RECONCILE_REQUIRED","REVIEW_PROGRESS"))
        self.assertEqual(result["verifiedTaskIds"],[])
        loop.assert_called_once()

    def test_command_reentry_45_minute_budget_survives_batch_boundaries(self):
        from datetime import datetime, timedelta, timezone
        from autopilot.profile_loop import run_profile_command
        cp=load_checkpoint_file(self.path)
        self.path.unlink()
        cp["timeBudget"]=start_budget(START,minutes=45)
        save_checkpoint_file(cp,self.path)
        ticks=[0]
        def clock():
            ticks[0]+=1
            return (datetime(2026,12,5,12,tzinfo=timezone.utc)+
                    timedelta(seconds=ticks[0])).isoformat()
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            result=run_profile_command(self.wt,"o/r",self.path,
                roadmap=[("v1","w","a"),("v2","w","b")],repair_ids=["a"],
                clock=clock,execute=True,verify_effect=self.receipt,
                verification_authorized=True,max_steps=1)
        self.assertEqual(result["status"],"COMPLETE")
        self.assertEqual(result["verifiedTaskIds"],["a","b"])
        self.assertGreater(result["batches"],1)
        self.assertEqual(load_checkpoint_file(self.path)["timeBudget"]["deadlineAt"],
                         "2026-12-05T12:45:00+00:00")
        self.assertEqual(self.calls,2)


    def test_command_reentry_rejects_empty_false_complete(self):
        from autopilot.profile_loop import run_profile_command
        with patch("autopilot.profile_loop.run_profile_loop",return_value={
                "status":"COMPLETE","steps":1,"verifiedTaskIds":[]}) as loop:
            result=run_profile_command(self.wt,"o/r",self.path,
                roadmap=[("v1","w","a"),("v2","w","b")],repair_ids=["a"],
                clock=lambda:START,execute=True,max_steps=1)
        self.assertEqual((result["status"],result["nextAction"]),
                         ("RECONCILE_REQUIRED","REVIEW_PROGRESS"))
        self.assertEqual(result["verifiedTaskIds"],[])
        loop.assert_called_once()

    def test_command_reentry_rejects_omitted_new_done_receipt(self):
        from autopilot.profile_loop import run_profile_command, run_profile_loop
        def omit(*args,**kwargs):
            result=run_profile_loop(*args,**kwargs)
            self.assertEqual(result["verifiedTaskIds"],["a"])
            return {**result,"verifiedTaskIds":[]}
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor), \
                patch("autopilot.profile_loop.run_profile_loop",side_effect=omit) as loop:
            result=run_profile_command(self.wt,"o/r",self.path,
                roadmap=[("v1","w","a"),("v2","w","b")],repair_ids=["a"],
                clock=lambda:START,execute=True,max_steps=1,
                verify_effect=self.receipt,verification_authorized=True)
        self.assertEqual((result["status"],result["nextAction"]),
                         ("RECONCILE_REQUIRED","REVIEW_PROGRESS"))
        self.assertEqual(result["verifiedTaskIds"],[])
        self.assertEqual(load_checkpoint_file(self.path)["tasks"][0]["state"],"DONE")
        self.assertEqual(self.calls,1)
        loop.assert_called_once()


    def test_five_development_passes_stop_before_sixth_version(self):
        from autopilot.profile_loop import run_profile_command
        cp=load_checkpoint_file(self.path)
        self.path.unlink()
        cp["tasks"]=[{"id":str(i),"state":"READY","dependsOn":[],
                      "acceptance":["check"],"evidence":[]} for i in range(6)]
        save_checkpoint_file(cp,self.path)
        roadmap=[("v"+str(i),"w",str(i)) for i in range(6)]
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            result=run_profile_command(self.wt,"o/r",self.path,roadmap=roadmap,
                repair_ids=[],clock=lambda:START,execute=True,verify_effect=self.receipt,
                verification_authorized=True,max_steps=2,development_passes=5)
        self.assertEqual(result["status"],"PASS_LIMIT")
        self.assertEqual(result["verifiedTaskIds"],["0","1","2","3","4"])
        self.assertEqual(self.calls,5)
        self.assertEqual(result["stopBeforePass"],7)
        cp=load_checkpoint_file(self.path)
        self.assertEqual(cp["profilePass"]["passNumber"],7)
        self.assertEqual(cp["tasks"][5]["state"],"READY")
        self.assertEqual(cp["timeBudget"]["deadlineAt"],start_budget(START,minutes=32)["deadlineAt"])

    def test_development_pass_cap_does_not_count_repair_as_development(self):
        from autopilot.profile_loop import run_profile_command
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            result=run_profile_command(self.wt,"o/r",self.path,
                roadmap=[("v1","w","a"),("v2","w","b")],repair_ids=["a"],
                clock=lambda:START,execute=True,verify_effect=self.receipt,
                verification_authorized=True,development_passes=1)
        self.assertEqual(result["status"],"COMPLETE")
        self.assertEqual(result["verifiedTaskIds"],["a","b"])
        self.assertEqual(self.calls,2)


    def test_repeat_five_pass_cycles_continues_same_deadline(self):
        from autopilot.profile_loop import run_profile_command
        cp=load_checkpoint_file(self.path)
        self.path.unlink()
        cp["timeBudget"]=start_budget(START,minutes=45)
        cp["tasks"]=[{"id":str(i),"state":"READY","dependsOn":[],
                      "acceptance":["check"],"evidence":[]} for i in range(12)]
        save_checkpoint_file(cp,self.path)
        roadmap=[("v"+str(i),"w",str(i)) for i in range(12)]
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            result=run_profile_command(self.wt,"o/r",self.path,roadmap=roadmap,
                repair_ids=[],clock=lambda:START,execute=True,verify_effect=self.receipt,
                verification_authorized=True,max_steps=2,development_passes=5,
                repeat_pass_cycles=True)
        self.assertEqual(result["status"],"COMPLETE")
        self.assertEqual(result["completedPassCycles"],2)
        self.assertEqual(result["verifiedTaskIds"],[str(i) for i in range(12)])
        self.assertEqual(self.calls,12)
        self.assertEqual(load_checkpoint_file(self.path)["timeBudget"]["deadlineAt"],
                         "2026-12-05T12:45:00+00:00")

    def test_repeated_cycle_checks_deadline_before_admission(self):
        from autopilot.profile_loop import run_profile_command
        cp=load_checkpoint_file(self.path)
        self.path.unlink()
        cp["timeBudget"]=start_budget(START,minutes=45)
        cp["tasks"]=[{"id":str(i),"state":"READY","dependsOn":[],
                      "acceptance":["check"],"evidence":[]} for i in range(6)]
        save_checkpoint_file(cp,self.path)
        roadmap=[("v"+str(i),"w",str(i)) for i in range(6)]
        # Expire only after the actual first cycle boundary has been returned.
        from autopilot.profile_loop import run_profile_loop
        expired=[False]
        def batch(*args,**kwargs):
            result=run_profile_loop(*args,**kwargs)
            if result["status"]=="PASS_LIMIT":
                expired[0]=True
            return result
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor), \
                patch("autopilot.profile_loop.run_profile_loop",side_effect=batch):
            result=run_profile_command(self.wt,"o/r",self.path,roadmap=roadmap,
                repair_ids=[],clock=lambda:"2026-12-05T12:45:00Z" if expired[0] else START,
                execute=True,verify_effect=self.receipt,verification_authorized=True,
                max_steps=2,development_passes=5,repeat_pass_cycles=True)
        self.assertEqual(result["status"],"TIME_END")
        self.assertEqual(result["completedPassCycles"],1)
        self.assertEqual(self.calls,5)
        self.assertEqual(load_checkpoint_file(self.path)["tasks"][5]["state"],"READY")


    def test_command_reports_long_observation_gaps_without_claiming_stall(self):
        from datetime import datetime, timedelta, timezone
        from autopilot.profile_loop import run_profile_command
        current=[datetime(2026,12,5,12,tzinfo=timezone.utc)]
        events=[]
        def verify(cp,task):
            current[0]+=timedelta(seconds=65)
            return self.receipt(cp,task)
        with patch("autopilot.profile_runner.invoke",side_effect=self.executor):
            result=run_profile_command(self.wt,"o/r",self.path,
                roadmap=[("v1","w","a"),("v2","w","b")],repair_ids=["a"],
                clock=lambda:current[0].isoformat(),execute=True,max_steps=1,
                verify_effect=verify,verification_authorized=True,
                report=lambda *args:events.append(args))
        self.assertEqual(result["status"],"COMPLETE")
        self.assertEqual(result["verifiedTaskIds"],["a","b"])
        gaps=[row for row in events if "reportObservationGap=" in row[1]]
        self.assertEqual(len(gaps),2)
        for status,detail,when in gaps:
            self.assertEqual(status,"OK")
            self.assertIn("reportObservationGap=65s; cause=UNKNOWN; stallUnconfirmed",detail)
            self.assertEqual(detail.count("reportObservationGap="),1)
            self.assertIsNotNone(when)
        self.assertEqual(load_checkpoint_file(self.path)["timeBudget"]["deadlineAt"],
                         "2026-12-05T12:32:00+00:00")


    def test_command_reports_saved_checkpoint_observation_gap_without_reset(self):
        from autopilot.profile_loop import run_profile_command
        events=[]
        with patch("autopilot.profile_runner.invoke") as invoked:
            result=run_profile_command(self.wt,"o/r",self.path,
                roadmap=[("v1","w","a"),("v2","w","b")],repair_ids=["a"],
                clock=lambda:"2026-12-05T12:01:05Z",execute=False,
                report=lambda *args:events.append(args),max_steps=1)
            invoked.assert_not_called()
        self.assertEqual(result["status"],"PLAN_ONLY")
        self.assertEqual(result["checkpointObservationGapSeconds"],65)
        gaps=[row for row in events if "checkpointObservationGap=" in row[1]]
        self.assertEqual(len(gaps),1)
        self.assertIn("checkpointObservationGap=65s; cause=UNKNOWN; no restart or stall proof",gaps[0][1])
        self.assertEqual(load_checkpoint_file(self.path)["timeBudget"]["deadlineAt"],
                         "2026-12-05T12:32:00+00:00")

    def test_checkpoint_gap_is_unknown_for_missing_or_regressed_clock(self):
        from autopilot.profile_loop import run_profile_command
        for now,status,gap in ((None,"OBSERVE_CLOCK",None),
                               ("2026-12-05T11:59:59Z","CLOCK_REGRESSED",None),
                               ("2026-12-05T12:32:00Z","TIME_END",1920)):
            with self.subTest(now=now),patch("autopilot.profile_runner.invoke") as invoked:
                events=[]
                result=run_profile_command(self.wt,"o/r",self.path,
                    roadmap=[("v1","w","a"),("v2","w","b")],repair_ids=["a"],
                    clock=lambda:now,execute=True,report=lambda *args:events.append(args))
                self.assertEqual(result["status"],status)
                self.assertEqual(result["checkpointObservationGapSeconds"],gap)
                self.assertEqual(any("checkpointObservationGap=" in row[1] for row in events),
                                 gap is not None)
                invoked.assert_not_called()
