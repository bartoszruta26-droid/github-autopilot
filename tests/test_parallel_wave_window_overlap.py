"""An advisory wave checks time per independent task, not as serial work."""
from copy import deepcopy
import unittest

from autopilot.parallel_wave import plan_wave


class ParallelWaveBudgetOverlapTest(unittest.TestCase):
    def test_two_independent_tasks_fit_one_observed_window_with_reserve(self):
        tasks = [
            {"taskId": name, "repository": "demo/example", "branch": name,
             "head": "a"*40, "observedHead": "a"*40,
             "dependenciesVerified": True, "priority": priority}
            for name, priority in (("too-long", 9), ("first", 8), ("second", 7), ("later", 6))
        ]
        workers = [
            {"workerId": worker, "available": True, "authorized": True}
            for worker in ("w1", "w2", "w3")
        ]
        scopes = {
            "w1": [("demo/example", "too-long"), ("demo/example", "first")],
            "w2": [("demo/example", "second")],
            "w3": [("demo/example", "later")],
        }
        kwargs = dict(worker_scopes=scopes, remaining_starts=2, remaining_seconds=30,
                      reserve_seconds=5, max_parallel=3, authorized=True,
                      estimates={"too-long": 26, "first": 25, "second": 25, "later": 1})
        before = deepcopy((tasks, workers, kwargs))
        result = plan_wave(tasks, workers, **kwargs)
        self.assertEqual([(row["taskId"], row["workerId"]) for row in result["assignments"]],
                         [("first", "w1"), ("second", "w2")])
        self.assertEqual(result["deferred"], {"too-long": "TIME_FIT", "later": "START_LIMIT"})
        self.assertEqual(result["execution"], "ADVISORY_ONLY")
        self.assertEqual((tasks, workers, kwargs), before)

        serial = plan_wave(tasks, workers, **{**kwargs, "max_parallel": 1})
        self.assertEqual([row["taskId"] for row in serial["assignments"]], ["first"])
        self.assertEqual(serial["deferred"]["second"], "NO_OBSERVED_SLOT")
