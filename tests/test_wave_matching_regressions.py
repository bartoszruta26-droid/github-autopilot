from itertools import product
import unittest

from autopilot.parallel_wave import plan_wave


def task(branch, i=0):
    return dict(taskId=f"{branch}-{i}", repository="Org/R", branch=branch,
                head="a"*40, observedHead="a"*40, priority=1, dependenciesVerified=True)


def plan(tasks, scopes=None, **options):
    workers = [dict(workerId=w, available=w != "off", authorized=True)
               for w in "abcd"]
    workers.append(dict(workerId="off", available=False, authorized=True))
    return plan_wave(tasks, workers, authorized=True, max_parallel=4,
                     worker_scopes=scopes, **options)


def inventory(*branches):
    return {w: [["org/r", b] for b in group]
            for w, group in zip("abcd", branches)} | {"off": []}


class WaveMatchingTests(unittest.TestCase):
    def test_invalid_occupied_pair(self):
        for pair in (None, (), {"org/r": 0, "x": 0}, ["org/r", "x", "y"]):
            with self.assertRaises(ValueError):
                plan([], occupied=[pair])

    def test_invalid_scope_even_when_inactive(self):
        for worker in ("a", "off"):
            with self.assertRaises(ValueError):
                plan([], inventory("", "", "", "") | {worker: [{"org/r": 0, "x": 0}]})

    def test_scope_order_and_duplicate_edges(self):
        scopes = inventory("xx", "x", "", "")
        result = plan([task("x")], dict(reversed(list(scopes.items()))))
        self.assertEqual(result["assignments"][0]["workerId"], "a")

    def test_occupied_alias(self):
        result = plan([task("x")], inventory("x", "", "", ""), occupied=[("ORG/R", "x")])
        self.assertEqual(result["deferred"], {"x-0": "BRANCH_OCCUPIED"})

    def test_repeated_resource_checks_every_head(self):
        with self.assertRaises(ValueError):
            plan([task("x"), task("x", 1) | {"head": "invalid"}])

    def test_unscoped_slots_after_deferral(self):
        result = plan([task(b, i) for i, b in enumerate("xxyzuv")])
        self.assertEqual([a["workerId"] for a in result["assignments"]], list("abcd"))

    def test_failed_search_does_not_block_independent_reassignment(self):
        result = plan([task(b, i) for i, b in enumerate("xyyuzv")],
                      inventory("xyu", "zv", "z", ""))
        self.assertEqual([a["workerId"] for a in result["assignments"]], list("acb"))
        self.assertEqual(set(result["deferred"].values()), {"NO_AUTHORIZED_RESOURCE_SLOT"})

    def test_fifo_across_sort_threshold(self):
        for n in (255, 256):
            result = plan([task(str(i)) for i in range(n)])
            self.assertEqual([a["branch"] for a in result["assignments"]], list("0123"))

    def test_estimate_outside_inventory(self):
        with self.assertRaises(ValueError):
            plan([task("x")], estimates={"other": 1})

    def test_all_three_by_three_graphs_against_brute_force(self):
        for groups in product(("", "x", "y", "z", "xy", "xz", "yz", "xyz"), repeat=3):
            result = plan([task(b) for b in "xyz"], inventory(*groups, ""))
            choices = product(*[" " + group for group in groups])
            best = max(tuple(b in row for b in "xyz") for row in choices
                       if all(row.count(b) <= 1 for b in "xyz"))
            assigned = result["assignments"]
            self.assertEqual([a["branch"] for a in assigned],
                             [b for b, keep in zip("xyz", best) if keep], groups)
            self.assertEqual(len({a["workerId"] for a in assigned}), len(assigned))
            for a in assigned:
                self.assertIn(a["branch"], groups["abc".index(a["workerId"])])

    def test_limit_counts_distinct_candidates(self):
        result = plan([task("x"), task("y")], inventory("xyyy", "y", "y", "y"),
                      remaining_starts=2)
        self.assertEqual([a["workerId"] for a in result["assignments"]], ["a", "b"])

    def test_reassignment_at_start_ceiling(self):
        result = plan([task("x"), task("y"), task("z")],
                      inventory("xy", "x", "x", "z"), remaining_starts=2)
        self.assertEqual([a["workerId"] for a in result["assignments"]], ["b", "a"])
        self.assertEqual(result["deferred"], {"z-0": "START_LIMIT"})

    def test_reassignment_at_parallel_ceiling(self):
        workers = [dict(workerId=w, available=True, authorized=True) for w in "abcd"]
        scopes = inventory("xw", "xy", "yz", "yz")
        del scopes["off"]
        result = plan_wave([task(b) for b in "xywz"], workers, max_parallel=3,
                           authorized=True, worker_scopes=scopes)
        self.assertEqual([a["workerId"] for a in result["assignments"]], list("bca"))
        self.assertEqual(result["deferred"], {"z-0": "NO_OBSERVED_SLOT"})

    def test_tail_still_validated_after_capacity(self):
        with self.assertRaises(ValueError):
            plan([task("x")], inventory("x", "x", "x", "x") | {"d": [["invalid", "x"]]},
                 remaining_starts=1)

    def test_empty_tasks_still_validate_scopes(self):
        with self.assertRaises(ValueError):
            plan([], inventory("", "", "", "") | {"a": [["org/r", "refs/heads/x"]]})

    def test_zero_starts_still_validate_scope(self):
        with self.assertRaises(ValueError):
            plan([task("x")], inventory("x", "", "", "") | {"b": [None]}, remaining_starts=0)

    def test_missing_and_excess_estimates_do_not_hide_exact_fit(self):
        result = plan([task("x", i) for i in range(3)], inventory("x", "", "", ""),
                      estimates={"x-1": 9, "x-2": 8}, remaining_seconds=10, reserve_seconds=2)
        self.assertEqual(result["deferred"], {"x-0": "ESTIMATE_MISSING", "x-1": "TIME_FIT"})
        self.assertEqual(result["assignments"][0]["taskId"], "x-2")

    def test_negative_usable_time_preserves_reason_order(self):
        result = plan([task("x"), task("y")], inventory("xy", "", "", ""),
                      estimates={"y-0": 1}, remaining_seconds=1, reserve_seconds=2)
        self.assertEqual(result["deferred"], {"x-0": "ESTIMATE_MISSING", "y-0": "TIME_FIT"})

    def test_unrelated_scopes_do_not_change_availability(self):
        result = plan([task("x")], inventory("a", "b", "c", "d"))
        self.assertEqual(result["observedAvailableWorkers"], 4)
        self.assertEqual(result["deferred"], {"x-0": "NO_AUTHORIZED_RESOURCE_SLOT"})

    def test_no_time_limit_ignores_reserve_for_matching(self):
        result = plan([task("x")], inventory("", "", "", "x"), reserve_seconds=1000)
        self.assertEqual(result["assignments"][0]["workerId"], "d")
