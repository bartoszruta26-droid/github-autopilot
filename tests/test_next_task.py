"""Regression tests for safe priority-aware next-task decisions."""
import unittest
from autopilot.next_task import choose_next

SHA = "a" * 40
def task(key, *, state="READY", deps=(), priority=50, impact=50, effort=1, **kw):
    return dict(id=key,state=state,dependsOn=list(deps),acceptance=["test"],
                evidence=["verified"] if state=="DONE" else [],
                priority=priority,impact=impact,effort=effort,**kw)

class NextTaskTests(unittest.TestCase):
    def pick(self,tasks,**kw):
        return choose_next(dict(repository="o/r",branch="main",head=SHA,tasks=tasks),
                           observed_head=kw.pop("observed_head",SHA),**kw)

    def test_priority_over_queue_order(self):
        self.assertEqual(self.pick([task("a"),task("b",priority=90)])["taskId"],"b")

    def test_dependencies_before_priority(self):
        self.assertEqual(self.pick([task("a"),task("b",priority=100,deps=["a"])])["taskId"],"a")

    def test_direct_unblocks_break_priority_tie(self):
        self.assertEqual(self.pick([task("a"),task("b"),task("c",deps=["b"])])["taskId"],"b")

    def test_only_immediately_eligible_dependents_break_priority_tie(self):
        # Both candidates are ready; only b would unlock an executable task.
        # Neither spent attempts nor an unverified external prerequisite may
        # make a look more valuable. A task needing both is not ready after one.
        rows = [
            task("a", impact=100),
            task("b", impact=1),
            task("done", state="DONE"),
            task("retry-spent", deps=["a"], attempts=3),
            task("external-pending", deps=["a"], externalDependsOn=["x/y#z"]),
            task("two-prerequisites", deps=["a", "b"]),
            task("ready-after-b", deps=["done", "b"]),
        ]
        for order in (rows, list(reversed(rows)), rows[3:] + rows[:3]):
            with self.subTest(order=[row["id"] for row in order]):
                self.assertEqual(self.pick(order), {"action": "EXECUTE", "taskId": "b"})

    def test_impact_then_effort_then_id_stable(self):
        rows=[task("z",impact=90,effort=2),task("a",impact=90,effort=2),
              task("b",impact=90,effort=3),task("c",impact=20)]
        self.assertEqual(self.pick(rows),self.pick(list(reversed(rows))))
        self.assertEqual(self.pick(rows)["taskId"],"a")

    def test_active_recovery_precedes_priority(self):
        self.assertEqual(self.pick([task("a",state="ACTIVE"),task("b",priority=100)])["action"],"RECONCILE_ACTIVE")

    def test_verify_precedes_new_mutation(self):
        self.assertEqual(self.pick([task("a",state="VERIFY"),task("b",priority=100)])["action"],"VERIFY_REMOTE")

    def test_stale_head_precedes_recovery(self):
        self.assertEqual(self.pick([task("a",state="ACTIVE")],observed_head="b"*40)["action"],"RECONCILE_HEAD")

    def test_missing_head_blocks(self):
        self.assertEqual(self.pick([task("a")],observed_head=None)["action"],"OBSERVE_HEAD")

    def test_external_dependencies_block_single_repo(self):
        self.assertEqual(self.pick([task("a",externalDependsOn=["x/y#z"])])["action"],"BLOCKED")

    def test_confirmed_operation_requires_verification(self):
        self.assertEqual(self.pick([task("a",operationKey="k")],confirmed_operations=["k"])["action"],"VERIFY_EXISTING")

    def test_confirmed_operation_waits_for_local_prerequisite_then_verifies(self):
        for state in ("READY", "BLOCKED"):
            target = task("known", state=state, deps=["prerequisite"],
                          operationKey="observed-operation", attempts=3, priority=100)
            independent = task("independent", priority=90)
            waiting = task("prerequisite", priority=5)
            with self.subTest(state=state):
                self.assertEqual(self.pick([target, waiting, independent],
                                           confirmed_operations=["observed-operation"]),
                                 {"action": "EXECUTE", "taskId": "independent"})
                done = task("prerequisite", state="DONE", priority=5)
                for rows in ([target, done, independent], [independent, done, target]):
                    self.assertEqual(self.pick(rows, confirmed_operations=["observed-operation"]),
                                     {"action": "VERIFY_EXISTING", "taskId": "known"})

    def test_confirmed_low_priority_before_new_mutation(self):
        p=self.pick([task("a",priority=1,operationKey="k"),task("b",priority=100)],confirmed_operations=["k"])
        self.assertEqual((p["action"],p["taskId"]),("VERIFY_EXISTING","a"))

    def test_done_and_blocked(self):
        self.assertEqual(self.pick([task("a",state="DONE")])["action"],"COMPLETE")
        self.assertEqual(self.pick([task("a",state="BLOCKED")])["action"],"BLOCKED")

    def test_invalid_ranking_values(self):
        for row in [task("a",priority=True),task("a",impact=101),task("a",effort=0)]:
            with self.subTest(row=row),self.assertRaises(ValueError):
                self.pick([row])

    def test_legacy_defaults_and_no_mutation(self):
        row=task("a")
        for field in ("priority","impact","effort"):
            del row[field]
        original=row.copy()
        self.assertEqual(self.pick([row])["taskId"],"a")
        self.assertEqual(row,original)

    def test_exhausted_ready_task_is_not_replayed(self):
        for attempts in (3, 4):
            self.assertEqual(self.pick([task("a", attempts=attempts)])["action"], "BLOCKED")

    def test_exhausted_high_priority_does_not_block_independent_ready(self):
        self.assertEqual(self.pick([task("a", attempts=3, priority=100),
                                    task("b", attempts=2, priority=1)]),
                         {"action": "EXECUTE", "taskId": "b"})

    def test_exhausted_operation_with_remote_proof_still_verified(self):
        self.assertEqual(self.pick([task("a", attempts=3, operationKey="known")],
                                   confirmed_operations=["known"]),
                         {"action": "VERIFY_EXISTING", "taskId": "a"})

    def test_exhausted_active_task_still_reconciled(self):
        self.assertEqual(self.pick([task("a", state="ACTIVE", attempts=3)])["action"],
                         "RECONCILE_ACTIVE")


    def test_resource_blocked_ready_does_not_prevent_independent_work(self):
        p=self.pick([task("a",priority=100),task("b",priority=1)],blocked_tasks=["a"])
        self.assertEqual(p,{"action":"EXECUTE","taskId":"b"})

    def test_resource_blocked_ready_cannot_unlock_dependency(self):
        rows=[task("a"),task("b",impact=90),task("c",deps=["a"])]
        self.assertEqual(self.pick(rows,blocked_tasks=["c"])["taskId"],"b")

    def test_blocked_task_can_still_reconcile_known_effect(self):
        self.assertEqual(self.pick([task("a",operationKey="known")],
                         blocked_tasks=["a"],confirmed_operations=["known"])["action"],"VERIFY_EXISTING")

    def test_invalid_blocker_ids_rejected(self):
        for blocked in ("a",["unknown"],["a","a"]):
            with self.subTest(blocked=blocked),self.assertRaises(ValueError):
                self.pick([task("a")],blocked_tasks=blocked)
