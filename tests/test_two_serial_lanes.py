"""Concurrent local lanes, each with ten strictly ordered fixture tasks.

No network, actual GitHub writes, or remote agent execution.
"""
import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
from threading import Barrier, Event
import unittest

from autopilot.local_coordinator import LocalCoordinator, CoordinatorConflict


def fixture_sha(lane, n):
    return hashlib.sha1(f"synthetic:{lane}:{n}".encode()).hexdigest()


class TwoSerialLanesTests(unittest.TestCase):
    def test_two_lanes_ten_verified_steps_each(self):
        self.run_lanes(("autopilot", "superpowers"))

    def test_three_lanes_ten_verified_steps_each(self):
        self.run_lanes(("autopilot", "superpowers", "third-worker"))

    def test_four_lanes_ten_verified_steps_each(self):
        self.run_lanes(("autopilot", "superpowers", "third-worker", "fourth-worker"))

    def test_three_lanes_progress_without_lockstep_after_first_claim(self):
        self.run_lanes(("slow", "fast-a", "fast-b"), independent=True)

    def run_lanes(self, lanes, *, independent=False):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "coordinator.sqlite"
            store = LocalCoordinator(path)
            inventory = {}
            for lane in lanes:
                worker = f"{lane}-owner"
                verifier = f"{lane}-verifier"
                branch = f"fixture/{lane}"
                owner = store.register_session(
                    repository="owner/repo", branch=branch, session_id=worker,
                    worker_id=worker, authorized=True)
                reviewer = store.register_session(
                    repository="owner/repo", branch=branch, session_id=verifier,
                    worker_id=verifier, authorized=True)
                keys = []
                for n in range(10):
                    row = store.register_task(
                        owner, worker_id=worker, task_id=f"step-{n}",
                        operation_key=f"{lane}-step-{n}", head=fixture_sha(lane, n),
                        dependencies=keys[-1:], authorized=True)
                    keys.append(row["taskKey"])
                inventory[lane] = (worker, verifier, owner, reviewer, keys)

            barrier = Barrier(len(lanes))
            fast_done = {lane: Event() for lane in lanes[1:]} if independent else {}
            failed = Event()

            def run_lane(lane):
                worker, verifier, owner, reviewer, keys = inventory[lane]
                local = LocalCoordinator(path)
                generations = []
                try:
                    for n, key in enumerate(keys):
                        current, result = fixture_sha(lane, n), fixture_sha(lane, n+1)
                        decision = local.plan_next(
                            owner, worker_id=worker, observed_head=current, authorized=True)
                        self.assertEqual(decision["action"], "CLAIM_CANDIDATE")
                        self.assertEqual(decision["task"]["taskKey"], key)
                        claim = local.claim(
                            owner, key, worker_id=worker, expected_revision=decision["task"]["revision"],
                            observed_head=current, authorized=True)
                        self.assertEqual(claim["state"], "CLAIMED")
                        generations.append(claim["lease"]["generation"])
                        # All lanes hold distinct claims at the first step.
                        # The independent fixture then lets two lanes finish
                        # while the first lane still holds its initial claim.
                        if not independent or n == 0:
                            barrier.wait(timeout=20)
                        if independent and n == 0 and lane == lanes[0]:
                            for done in fast_done.values():
                                self.assertTrue(done.wait(timeout=30))
                            self.assertFalse(failed.is_set())
                        pending = local.submit_result(
                            owner, key, worker_id=worker, expected_revision=claim["revision"],
                            generation=claim["lease"]["generation"], result_head=result,
                            authorized=True)
                        self.assertEqual(pending["state"], "VERIFY")
                        if n+1 < len(keys):
                            with self.assertRaises(CoordinatorConflict):
                                local.claim(owner, keys[n+1], worker_id=worker,
                                    expected_revision=0, observed_head=result, authorized=True)
                        complete = local.verify_result(
                            reviewer, key, worker_id=verifier, expected_revision=pending["revision"],
                            observed_commit=result, observed_head=result, content_match=True,
                            diff_in_scope=True, ci_head=result, ci_status="success",
                            executor_stopped=True, evidence_id=f"fixture-{lane}-{n}",
                            authorized=True, authenticated=True)
                        self.assertEqual(complete["state"], "DONE")
                    self.assertEqual(local.plan_next(owner, worker_id=worker,
                        observed_head=fixture_sha(lane, 10), authorized=True)["action"], "COMPLETE")
                    self.assertEqual(generations, list(range(1, 11)))
                    report = local.dashboard(owner, worker_id=worker, authorized=True)
                    if independent and lane in fast_done:
                        fast_done[lane].set()
                    return report
                except BaseException:
                    failed.set()
                    barrier.abort()
                    for done in fast_done.values():
                        done.set()
                    raise

            with ThreadPoolExecutor(max_workers=len(lanes)) as pool:
                reports = list(pool.map(run_lane, lanes))
            self.assertEqual(sum(r["verifiedResults"] for r in reports), 10 * len(lanes))
            for report in reports:
                self.assertEqual(report["states"]["DONE"], 10)
                self.assertEqual(report["reservedAttempts"], 10)
                self.assertEqual(sum(report["states"][s] for s in
                    ("READY", "CLAIMED", "VERIFY", "QUARANTINED", "BLOCKED")), 0)


if __name__ == "__main__":
    unittest.main()
