"""Independent matching oracle and 24-slot advisory capacity fixtures."""
from itertools import permutations
import unittest

from autopilot.parallel_wave import plan_wave


def task(tid):
    return dict(taskId=tid, repository="owner/repo", branch=tid,
                head="a"*40, observedHead="a"*40,
                dependenciesVerified=True, priority=1)


def worker(wid, **changes):
    return dict(dict(workerId=wid, available=True, authorized=True), **changes)


class WaveCapacityTests(unittest.TestCase):
    def test_all_small_scope_graphs_against_independent_exhaustive_oracle(self):
        # Exhaustively examine all 512 bipartite graphs on 3 x 3 vertices.
        # Enumerating partial assignments is independent of augmenting paths.
        ids = ("t0", "t1", "t2")
        ws = ("w0", "w1", "w2")
        tasks = [task(t) for t in ids]
        workers = [worker(w) for w in ws]
        for mask in range(1 << 9):
            edges = {(t, w) for i, t in enumerate(ids)
                     for j, w in enumerate(ws) if mask & (1 << (3*i+j))}
            scopes = {w: [("owner/repo", t) for t in ids if (t,w) in edges]
                      for w in ws}
            for limit in (1, 2, 3):
                with self.subTest(mask=mask, limit=limit):
                    best = (0, (0, 0, 0))
                    for n in range(1, limit+1):
                        for chosen in permutations(ids, n):
                            for assigned in permutations(ws, n):
                                if all(pair in edges for pair in zip(chosen, assigned)):
                                    score = (n, tuple(int(t in chosen) for t in ids))
                                    best = max(best, score)
                    result = plan_wave(tasks, workers, worker_scopes=scopes,
                                       max_parallel=limit, authorized=True)
                    pairs = [(r["taskId"], r["workerId"]) for r in result["assignments"]]
                    chosen = {t for t, _ in pairs}
                    self.assertEqual((len(pairs), tuple(int(t in chosen) for t in ids)), best)
                    self.assertEqual(len({w for _, w in pairs}), len(pairs))
                    self.assertTrue(all(pair in edges for pair in pairs))
                    self.assertEqual(result["execution"], "ADVISORY_ONLY")

    def test_twenty_four_slot_augmenting_path_preserves_every_task(self):
        ids = [f"t{i}" for i in range(24)]
        ws = [f"w{i}" for i in range(24)]
        scopes = {w: [("owner/repo", ids[i])] for i, w in enumerate(ws)}
        for i in range(23):
            scopes[ws[i+1]].append(("owner/repo", ids[i]))
        scopes[ws[0]].append(("owner/repo", ids[-1]))
        # Last task has only w0; all 23 earlier assignments must move.
        scopes[ws[-1]].remove(("owner/repo", ids[-1]))
        result = plan_wave([task(t) for t in ids], [worker(w) for w in ws],
                           worker_scopes=scopes, max_parallel=24, authorized=True)
        self.assertEqual([r["taskId"] for r in result["assignments"]], ids)
        self.assertEqual([r["workerId"] for r in result["assignments"]], ws[1:]+ws[:1])
        self.assertEqual(result["deferred"], {})
        self.assertEqual(result["observedAvailableWorkers"], 24)

    def test_observed_capacity_is_not_inferred_from_inventory_size(self):
        tasks = [task(f"t{i}") for i in range(30)]
        workers = [worker(f"w{i}", available=i < 4, authorized=i != 3)
                   for i in range(30)]
        result = plan_wave(tasks, workers, max_parallel=24, authorized=True)
        self.assertEqual(result["observedAvailableWorkers"], 3)
        self.assertEqual(len(result["assignments"]), 3)
        self.assertEqual(set(result["deferred"].values()), {"NO_OBSERVED_SLOT"})
        self.assertEqual(result["execution"], "ADVISORY_ONLY")
