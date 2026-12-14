"""Local synthetic 3 x 10 regression: isolate an unresolved lane."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autopilot.local_coordinator import LocalCoordinator, CoordinatorConflict


def digest(lane, n):
    return sha1(f"quarantine-fixture:{lane}:{n}".encode()).hexdigest()


class QuarantinedLaneIsolationTests(unittest.TestCase):
    def test_two_healthy_lanes_finish_before_independent_recovery_of_third(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "coordinator.sqlite"
            store = LocalCoordinator(path)
            lanes = {}
            for lane in ("blocked", "healthy-a", "healthy-b"):
                worker, verifier = lane + "-owner", lane + "-verifier"
                scope = dict(repository="owner/repo", branch="fixture/" + lane,
                             authorized=True)
                owner = store.register_session(session_id=worker, worker_id=worker, **scope)
                reviewer = store.register_session(session_id=verifier, worker_id=verifier, **scope)
                keys = []
                for n in range(10):
                    row = store.register_task(owner, worker_id=worker,
                        task_id=f"step-{n}", operation_key=f"{lane}-step-{n}",
                        head=digest(lane, n), dependencies=keys[-1:], authorized=True)
                    keys.append(row["taskKey"])
                lanes[lane] = worker, verifier, owner, reviewer, keys

            worker, verifier, owner, reviewer, keys = lanes["blocked"]
            claim = store.claim(owner, keys[0], worker_id=worker, expected_revision=0,
                                observed_head=digest("blocked", 0), authorized=True)
            quarantine = store.quarantine(owner, keys[0], worker_id=worker,
                            expected_revision=claim["revision"], authorized=True)
            self.assertEqual(quarantine["state"], "QUARANTINED")

            def finish(lane):
                local = LocalCoordinator(path)
                w, v, o, r, tasks = lanes[lane]
                for n, key in enumerate(tasks):
                    current, result = digest(lane, n), digest(lane, n+1)
                    plan = local.plan_next(o, worker_id=w, observed_head=current,
                                           authorized=True)
                    self.assertEqual(plan["action"], "CLAIM_CANDIDATE")
                    self.assertEqual(plan["task"]["taskKey"], key)
                    claimed = local.claim(o, key, worker_id=w,
                        expected_revision=plan["task"]["revision"],
                        observed_head=current, authorized=True)
                    pending = local.submit_result(o, key, worker_id=w,
                        expected_revision=claimed["revision"],
                        generation=claimed["lease"]["generation"],
                        result_head=result, authorized=True)
                    self.assertEqual(pending["state"], "VERIFY")
                    done = local.verify_result(r, key, worker_id=v,
                        expected_revision=pending["revision"], observed_commit=result,
                        observed_head=result, content_match=True, diff_in_scope=True,
                        ci_head=result, ci_status="success", executor_stopped=True,
                        evidence_id=f"verified-{lane}-{n}", authorized=True, authenticated=True)
                    self.assertEqual(done["state"], "DONE")
                self.assertEqual(local.plan_next(o, worker_id=w,
                    observed_head=digest(lane, 10), authorized=True)["action"], "COMPLETE")
                return local.dashboard(o, worker_id=w, authorized=True)

            with ThreadPoolExecutor(max_workers=2) as pool:
                reports = list(pool.map(finish, ("healthy-a", "healthy-b")))
            self.assertEqual(sum(r["verifiedResults"] for r in reports), 20)
            blocked = store.dashboard(owner, worker_id=worker, authorized=True)
            self.assertEqual(blocked["verifiedResults"], 0)
            self.assertEqual(blocked["states"]["QUARANTINED"], 1)
            self.assertEqual(blocked["states"]["READY"], 9)
            self.assertEqual(store.plan_next(owner, worker_id=worker,
                observed_head=digest("blocked", 0), authorized=True)["action"], "RECONCILE")
            with self.assertRaises(CoordinatorConflict):
                store.reconcile_absence(reviewer, keys[0], worker_id=verifier,
                    expected_revision=quarantine["revision"], observed_head=digest("blocked", 0),
                    effect_absent=True, executor_stopped=False, evidence_id="unconfirmed",
                    authorized=True, authenticated=True)
            ready = store.reconcile_absence(reviewer, keys[0], worker_id=verifier,
                expected_revision=quarantine["revision"], observed_head=digest("blocked", 0),
                effect_absent=True, executor_stopped=True, evidence_id="fixture-no-effect",
                authorized=True, authenticated=True)
            self.assertEqual((ready["state"], ready["attempts"]), ("READY", 1))
            recovered = finish("blocked")
            self.assertEqual(recovered["verifiedResults"], 10)
            self.assertEqual(recovered["reservedAttempts"], 11)
            self.assertEqual(sum(r["verifiedResults"] for r in reports) +
                             recovered["verifiedResults"], 30)
            self.assertEqual(recovered["states"]["QUARANTINED"], 0)
