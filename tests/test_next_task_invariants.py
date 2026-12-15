"""Synthetic queue regressions; no remote execution."""
import copy
import itertools
import unittest

from autopilot.next_task import choose_next

SHA = "a" * 40


def task(key, deps=(), **kw):
    return dict(id=key, state="READY", dependsOn=list(deps), acceptance=["test"],
                evidence=[], priority=50, impact=50, effort=1) | kw


def pick(rows, **kwargs):
    return choose_next(dict(repository="o/r", branch="main", head=SHA, tasks=rows),
                       **(dict(observed_head=SHA) | kwargs))


class NextTaskInvariants(unittest.TestCase):
    def test_rank_is_independent_of_all_queue_permutations(self):
        rows = [task("a", impact=90), task("b", impact=10),
                task("c", ["b"]), task("d", ["b"])]
        for order in itertools.permutations(rows):
            with self.subTest(order=[x["id"] for x in order]):
                self.assertEqual(pick(list(order)), {"action": "EXECUTE", "taskId": "b"})

    def test_two_unfinished_dependencies_do_not_count_as_direct_unlock(self):
        rows = [task("a"), task("b", impact=90),
                task("c", ["a", "b"])]
        self.assertEqual(pick(rows)["taskId"], "b")

    def test_exhausted_dependent_does_not_inflate_unlock_score(self):
        rows = [task("a"), task("b", impact=90),
                task("c", ["a"], attempts=3)]
        self.assertEqual(pick(rows)["taskId"], "b")

    def test_external_dependent_does_not_inflate_unlock_score(self):
        rows = [task("a"), task("b", impact=90),
                task("c", ["a"], externalDependsOn=["x/y#z"])]
        self.assertEqual(pick(rows)["taskId"], "b")

    def test_completed_dependency_allows_direct_unlock(self):
        rows = [task("a"), task("b", impact=90),
                task("d", state="DONE", evidence=["verified"]),
                task("c", ["a", "d"])]
        self.assertEqual(pick(rows)["taskId"], "a")

    def test_known_operation_with_unfinished_dependency_not_selected(self):
        rows = [task("a"), task("b", ["a"], operationKey="known")]
        self.assertEqual(pick(rows, confirmed_operations=["known"]),
                         {"action": "EXECUTE", "taskId": "a"})

    def test_unknown_remote_operation_does_not_change_ranking(self):
        rows = [task("a", priority=90), task("b", operationKey="local")]
        self.assertEqual(pick(rows, confirmed_operations=["other"]), pick(rows))

    def test_stale_head_blocks_even_known_operation(self):
        rows = [task("a", operationKey="known")]
        self.assertEqual(pick(rows, observed_head="b"*40,
                              confirmed_operations=["known"])["action"], "RECONCILE_HEAD")

    def test_no_mutation_when_all_candidates_resource_blocked(self):
        rows = [task("a"), task("b")]
        self.assertEqual(pick(rows, blocked_tasks=["a", "b"]),
                         {"action": "BLOCKED", "taskId": None})

    def test_ranking_and_reconciliation_do_not_mutate_nested_inputs(self):
        rows = [task("a", operationKey="known"), task("b", ["a"])]
        before = copy.deepcopy(rows)
        pick(rows)
        pick(rows, confirmed_operations=["known"])
        self.assertEqual(rows, before)
