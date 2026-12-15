"""A dry-run reassignment must not alter any observed input inventory."""
from copy import deepcopy
import unittest

from autopilot.parallel_wave import plan_wave


class ImmutablePlannerInputs(unittest.TestCase):
    def test_augmenting_path_preserves_inputs_and_repeats_exact_plan(self):
        repo = "fixture/planner"
        tasks = [dict(taskId=tid, repository=repo, branch=tid, head="a"*40,
                      observedHead="a"*40, dependenciesVerified=True, priority=priority)
                 for tid,priority in (("one",10),("two",5),("busy",1))]
        workers = [dict(workerId=wid,available=True,authorized=True)
                   for wid in ("flexible","specialist")]
        options = dict(occupied=[(repo,"busy")], estimates={"one":8,"two":9,"busy":2},
                       worker_scopes={"flexible":[(repo,"one"),(repo,"two")],
                                      "specialist":[(repo,"one")]},
                       max_parallel=2, remaining_seconds=12, authorized=True)
        expected = deepcopy((tasks,workers,options))
        first = plan_wave(tasks,workers,**options)
        self.assertEqual((tasks,workers,options),expected)
        self.assertEqual(first,plan_wave(tasks,workers,**options))
        self.assertEqual([(r["taskId"],r["workerId"]) for r in first["assignments"]],
                         [("one","specialist"),("two","flexible")])
        self.assertEqual(first["deferred"],{"busy":"BRANCH_OCCUPIED"})
