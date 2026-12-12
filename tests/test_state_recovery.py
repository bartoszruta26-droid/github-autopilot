"""Recovery decisions must not replay a recorded commit."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from autopilot.checkpoint import plan_resume, save_checkpoint_file, load_checkpoint_file, validate_checkpoint
from autopilot.next_task import choose_next
from autopilot.multi_repo import select_next
from autopilot.continuity import decide_run

SHA="a"*40
COMMIT="b"*40
def task(key="one", **kw):
    return {"id":key,"state":"READY","dependsOn":[],"acceptance":["check"],
            "evidence":[],**kw}
def cp(*tasks, **kw):
    return {"repository":"o/r","branch":"main","head":SHA,"version":1,"tasks":list(tasks),**kw}
def project(snapshot):
    return {"repository":snapshot["repository"],"branch":snapshot["branch"],"priority":50,"checkpoint":snapshot}
def decisions(snapshot):
    return [plan_resume(snapshot,observed_head=SHA),
            choose_next(snapshot,observed_head=SHA),
            select_next([project(snapshot)],observed_heads={"o/r":SHA}),
            decide_run(snapshot,observed_head=SHA)]

class StateRecoveryTests(unittest.TestCase):
    def test_observed_resume_clock_respects_persisted_deadline(self):
        from autopilot.time_budget import start_budget, make_retry_after
        start = "2026-12-12T10:00:00Z"
        snapshot = cp(task(), timeBudget=start_budget(start, minutes=1))
        for planner in (plan_resume, choose_next):
            for now, expected in (("2026-12-12T09:59:59Z", "CLOCK_REGRESSED"),
                                  ("2026-12-12T10:00:59Z", "EXECUTE"),
                                  ("2026-12-12T10:01:00Z", "TIME_END")):
                with self.subTest(planner=planner.__name__, now=now):
                    self.assertEqual(planner(snapshot, observed_head=SHA, observed_at=now)["action"],
                                     expected)
            waiting = dict(snapshot, retryAfter=make_retry_after(start, 120, "receipt"))
            decision = planner(waiting, observed_head=None, observed_at="2026-12-12T10:01:01Z")
            self.assertEqual(decision, {"action": "TIME_END", "taskId": None})

    def test_legacy_ready_commit_is_reconciled_not_replayed(self):
        for result in decisions(cp(task(commitSha=COMMIT),task("next"))):
            self.assertEqual((result["action"],result["taskId"]),("VERIFY_REMOTE","one"))

    def test_exhausted_ready_commit_still_requires_verification(self):
        for result in decisions(cp(task(commitSha=COMMIT,attempts=3))):
            self.assertEqual(result["action"],"VERIFY_REMOTE")

    def test_blocked_commit_is_not_silently_discarded(self):
        for result in decisions(cp(task(state="BLOCKED",commitSha=COMMIT),task("next"))):
            self.assertEqual(result["action"],"VERIFY_REMOTE")

    def test_active_recovery_keeps_precedence(self):
        for result in decisions(cp(task(commitSha=COMMIT),task("active",state="ACTIVE"))):
            self.assertEqual((result["action"],result["taskId"]),("RECONCILE_ACTIVE","active"))

    def test_portfolio_can_continue_independent_branch(self):
        a=cp(task(commitSha=COMMIT))
        b=cp(task("other"),repository="o/s")
        result=select_next([project(a),project(b)],observed_heads={"o/r":SHA,"o/s":SHA})
        self.assertEqual((result["action"],result["repository"]),("EXECUTE","o/s"))

    def test_portfolio_observes_recorded_commit_branch_before_verifying(self):
        a=cp(task(commitSha=COMMIT))
        result=select_next([project(a)],observed_heads={})
        self.assertEqual(result["action"],"OBSERVE_HEAD")

    def test_ready_commit_can_migrate_to_verify_without_losing_evidence(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"state.json"
            original=cp(task(commitSha=COMMIT,evidence=["write observed"]))
            save_checkpoint_file(original,path)
            updated=deepcopy(original)
            updated["checkpointRevision"]=1
            updated["tasks"][0]["state"]="VERIFY"
            save_checkpoint_file(updated,path,expected_revision=0)
            self.assertEqual(load_checkpoint_file(path),updated)

    def test_control_characters_in_checkpoint_identity_rejected(self):
        for snapshot in (cp(task("bad\x7f")),cp(task(operationKey="bad\nkey")),
                         cp(task(),branch="bad\nbranch")):
            with self.subTest(snapshot=snapshot),self.assertRaises(ValueError):
                validate_checkpoint(snapshot)

    def test_evidenced_pending_task_cannot_change_acceptance(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"state.json"
            original=cp(task(state="VERIFY",commitSha=COMMIT,evidence=["write observed"]))
            save_checkpoint_file(original,path)
            updated=deepcopy(original)
            updated["checkpointRevision"]=1
            updated["tasks"][0]["acceptance"]=["easier check"]
            with self.assertRaises(ValueError):
                save_checkpoint_file(updated,path,expected_revision=0)
            self.assertEqual(load_checkpoint_file(path),original)


class DurableExecutionEvidenceTests(unittest.TestCase):
    def assert_rejected_revision(self, original, mutate):
        with TemporaryDirectory() as d:
            path=Path(d)/"state.json"
            save_checkpoint_file(original,path)
            updated=deepcopy(original)
            updated["checkpointRevision"]=1
            mutate(updated)
            with self.assertRaises(ValueError):
                save_checkpoint_file(updated,path,expected_revision=0)
            self.assertEqual(load_checkpoint_file(path),original)

    def test_evidenced_blocked_task_cannot_disappear(self):
        self.assert_rejected_revision(cp(task(state="BLOCKED",evidence=["observed timeout"])),
                                      lambda x:x["tasks"].clear())

    def test_pending_evidence_cannot_be_erased_before_commit(self):
        for state in ("ACTIVE","VERIFY","BLOCKED","READY"):
            with self.subTest(state=state):
                self.assert_rejected_revision(cp(task(state=state,evidence=["observed result"])),
                    lambda x:x["tasks"][0].update(evidence=[]))

    def test_started_acceptance_is_immutable_before_commit(self):
        for fields in ({"state":"ACTIVE"},{"state":"VERIFY"},{"attempts":1},
                       {"state":"BLOCKED","evidence":["observed failure"]}):
            with self.subTest(fields=fields):
                self.assert_rejected_revision(cp(task(**fields)),
                    lambda x:x["tasks"][0].update(acceptance=["weaker"]))

    def test_started_local_dependencies_cannot_change(self):
        original=cp(task("source",state="DONE",evidence=["proof"]),task("one",
                    state="ACTIVE",dependsOn=["source"]))
        self.assert_rejected_revision(original,lambda x:x["tasks"][1].update(dependsOn=[]))

    def test_completed_external_dependencies_cannot_change(self):
        original=cp(task(state="DONE",evidence=["proof"],externalDependsOn=["o/s#source"]))
        self.assert_rejected_revision(original,lambda x:x["tasks"][0].update(externalDependsOn=[]))

    def test_unstarted_task_can_still_be_replanned(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"state.json"
            original=cp(task(operationKey="planned"))
            save_checkpoint_file(original,path)
            updated=deepcopy(original)
            updated["checkpointRevision"]=1
            updated["tasks"][0]["acceptance"]=["revised before first attempt"]
            save_checkpoint_file(updated,path,expected_revision=0)
            self.assertEqual(load_checkpoint_file(path),updated)

    def test_evidence_can_be_appended_without_commit(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"state.json"
            original=cp(task(state="VERIFY",evidence=["readback"]))
            save_checkpoint_file(original,path)
            updated=deepcopy(original)
            updated["checkpointRevision"]=1
            updated["tasks"][0]["evidence"].append("tests observed")
            save_checkpoint_file(updated,path,expected_revision=0)
            self.assertEqual(load_checkpoint_file(path),updated)

    def test_invalid_external_dependency_identity_rejected(self):
        for dependency in ("./r#source","o/..#source","o/s#bad\nname","o/s#bad\x7fname"):
            with self.subTest(dependency=dependency),self.assertRaises(ValueError):
                validate_checkpoint(cp(task(externalDependsOn=[dependency])))

    def test_adaptation_rejects_rewritten_historical_dependency(self):
        from autopilot.continuity import record_run_outcome
        baseline=cp(task("source",state="DONE",evidence=["source"]),
                    task("one",state="DONE",evidence=["proof"],dependsOn=["source"]))
        updated=deepcopy(baseline)
        updated["tasks"][1]["dependsOn"]=[]
        with self.assertRaises(ValueError):
            record_run_outcome(baseline,updated,verified_ids=[],observed_head=SHA)


class BlockedKnownEffectTests(unittest.TestCase):
    def decisions_with_known(self, snapshot, confirmed=("known",)):
        return [plan_resume(snapshot,observed_head=SHA,confirmed_operations=confirmed),
                choose_next(snapshot,observed_head=SHA,confirmed_operations=confirmed),
                select_next([project(snapshot)],observed_heads={"o/r":SHA},
                            confirmed_operations=confirmed),
                decide_run(snapshot,observed_head=SHA,confirmed_operations=confirmed)]

    def test_confirmed_blocked_effect_recovered_before_new_write(self):
        snapshot=cp(task("next"),task("old",state="BLOCKED",operationKey="known",attempts=3))
        for result in self.decisions_with_known(snapshot):
            self.assertEqual((result["action"],result["taskId"]),("VERIFY_EXISTING","old"))

    def test_unconfirmed_blocked_task_is_not_replayed(self):
        snapshot=cp(task("next"),task("old",state="BLOCKED",operationKey="known"))
        for result in self.decisions_with_known(snapshot,confirmed=()):
            self.assertEqual((result["action"],result["taskId"]),("EXECUTE","next"))

    def test_only_blocked_confirmed_effect_is_recovered(self):
        snapshot=cp(task(state="BLOCKED",operationKey="known"))
        for result in self.decisions_with_known(snapshot):
            self.assertEqual((result["action"],result["taskId"]),("VERIFY_EXISTING","one"))

    def test_blocked_effect_requires_completed_local_dependencies(self):
        snapshot=cp(task("source"),task("old",state="BLOCKED",operationKey="known",dependsOn=["source"]))
        for result in self.decisions_with_known(snapshot):
            self.assertEqual((result["action"],result["taskId"]),("EXECUTE","source"))

    def test_blocked_effect_waiting_for_external_head_protects_branch(self):
        a=cp(task("source",state="DONE",evidence=["proof"]),repository="o/s")
        b=cp(task("next"),task("old",state="BLOCKED",operationKey="known",
                             externalDependsOn=["o/s#source"]))
        result=select_next([project(a),project(b)],observed_heads={"o/r":SHA},
                           confirmed_dependencies=["o/s#source"],confirmed_operations=["known"])
        self.assertEqual(result,{"action":"OBSERVE_HEAD","repository":"o/s","taskId":None})

    def test_blocked_effect_with_fresh_external_head_recovered(self):
        a=cp(task("source",state="DONE",evidence=["proof"]),repository="o/s")
        b=cp(task("next"),task("old",state="BLOCKED",operationKey="known",
                             externalDependsOn=["o/s#source"]))
        result=select_next([project(a),project(b)],observed_heads={"o/r":SHA,"o/s":SHA},
                           confirmed_dependencies=["o/s#source"],confirmed_operations=["known"])
        self.assertEqual(result,{"action":"VERIFY_EXISTING","repository":"o/r","taskId":"old"})

    def test_blocked_effect_does_not_bypass_external_dependency(self):
        a=cp(task("source",state="DONE",evidence=["proof"]),repository="o/s")
        b=cp(task("next"),task("old",state="BLOCKED",operationKey="known",
                             externalDependsOn=["o/s#source"]))
        result=select_next([project(a),project(b)],observed_heads={"o/r":SHA,"o/s":SHA},
                           confirmed_operations=["known"])
        self.assertEqual(result,{"action":"EXECUTE","repository":"o/r","taskId":"next"})
