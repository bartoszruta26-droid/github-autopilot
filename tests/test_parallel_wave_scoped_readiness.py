"""Offline selection checks; worker and task observations below are fixtures."""
import unittest

from autopilot.parallel_wave import plan_wave


def task(tid, priority):
    return dict(taskId=tid, repository="example/project", branch=tid,
                head="a"*40, observedHead="a"*40,
                dependenciesVerified=True, priority=priority)


class ScopedReadinessTests(unittest.TestCase):
    def test_unavailable_specialist_leaves_start_for_scoped_ready_work(self):
        for available, authorized in ((False, True), (True, False), (False, False)):
            for order in (("specialist", "generalist"), ("generalist", "specialist")):
                with self.subTest(available=available, authorized=authorized, order=order):
                    workers = {
                        "specialist": dict(workerId="specialist", available=available,
                                           authorized=authorized),
                        "generalist": dict(workerId="generalist", available=True,
                                           authorized=True),
                    }
                    scopes = {"specialist": [("example/project", "first")],
                              "generalist": [("example/project", "next")]}
                    result = plan_wave(
                        [task("first", 100), task("next", 1)],
                        [workers[name] for name in order],
                        authorized=True, worker_scopes=scopes, max_parallel=2,
                        remaining_starts=1,
                    )
                    self.assertEqual(result["observedAvailableWorkers"], 1)
                    self.assertEqual(result["assignments"], [
                        dict(taskId="next", workerId="generalist",
                             repository="example/project", branch="next", head="a"*40),
                    ])
                    self.assertEqual(result["deferred"],
                                     {"first": "NO_AUTHORIZED_RESOURCE_SLOT"})
                    self.assertEqual(result["execution"], "ADVISORY_ONLY")

    def test_when_specialist_is_ready_priority_spends_the_single_start(self):
        workers = [dict(workerId=wid, available=True, authorized=True)
                   for wid in ("generalist", "specialist")]
        result = plan_wave(
            [task("next", 1), task("first", 100)], workers,
            authorized=True, max_parallel=2, remaining_starts=1,
            worker_scopes={"generalist": [("example/project", "next")],
                           "specialist": [("example/project", "first")]},
        )
        self.assertEqual(result["observedAvailableWorkers"], 2)
        self.assertEqual([(r["taskId"], r["workerId"])
                          for r in result["assignments"]], [("first", "specialist")])
        self.assertEqual(result["deferred"], {"next": "START_LIMIT"})
