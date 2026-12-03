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
