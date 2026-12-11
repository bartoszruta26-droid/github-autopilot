import unittest
from autopilot.parallel_wave import plan_wave


def task(tid, **changes):
    return {"taskId": tid, "repository": "owner/repo", "branch": tid,
            "head": "a" * 40, "observedHead": "a" * 40,
            "dependenciesVerified": True, "priority": 1, **changes}


def worker(wid, **changes):
    return {"workerId": wid, "available": True, "authorized": True, **changes}


def plan(tasks, scopes, **changes):
    return plan_wave(tasks, [worker(w) for w in scopes], worker_scopes=scopes,
                     **{"max_parallel": 24, "authorized": True, **changes})


def pairs(result):
    return [(a["taskId"], a["workerId"]) for a in result["assignments"]]


class MatchingTests(unittest.TestCase):
    def test_flexible_worker_does_not_starve_specialist(self):
        scopes = {"flex": [("owner/repo", "a"), ("owner/repo", "b")],
                  "special": [("owner/repo", "a")]}
        result = plan([task("a", priority=10), task("b")], scopes)
        self.assertEqual(pairs(result), [("a", "special"), ("b", "flex")])
        self.assertEqual(result["deferred"], {})

    def test_multi_hop_reassignment_preserves_all_prior_tasks(self):
        scopes = {"w1": [("owner/repo", "a"), ("owner/repo", "c")],
                  "w2": [("owner/repo", "a"), ("owner/repo", "b")],
                  "w3": [("owner/repo", "b")]}
        self.assertEqual(pairs(plan([task("a"), task("b"), task("c")], scopes)),
                         [("a", "w2"), ("b", "w3"), ("c", "w1")])

    def test_failed_reassignment_preserves_previous_priority_and_worker(self):
        scopes = {"w1": [("owner/repo", "a"), ("owner/repo", "b")],
                  "w2": [("owner/repo", "c")]}
        result = plan([task("a", priority=10), task("b")], scopes)
        self.assertEqual(pairs(result), [("a", "w1")])
        self.assertEqual(result["deferred"], {"b": "NO_AUTHORIZED_RESOURCE_SLOT"})

    def test_full_ref_cannot_alias_task_occupied_or_worker_resources(self):
        for source in ("task", "occupied", "worker"):
            with self.subTest(source=source):
                full = ("owner/repo", "refs/heads/a")
                tasks = [task("a"), task("b", branch=full[1] if source == "task" else "b")]
                scopes = {"w1": [("owner/repo", "a")],
                          "w2": [full if source == "worker" else ("owner/repo", "b")]}
                with self.assertRaisesRegex(ValueError, "canonical short branch"):
                    plan(tasks, scopes, occupied=[full] if source == "occupied" else [])

    def test_start_cap_prevents_extra_assignment(self):
        scopes = {"w1": [("owner/repo", "a"), ("owner/repo", "b")],
                  "w2": [("owner/repo", "a")]}
        result = plan([task("a"), task("b")], scopes, remaining_starts=1)
        self.assertEqual(pairs(result), [("a", "w1")])
        self.assertEqual(result["deferred"], {"b": "START_LIMIT"})

    def test_ten_independent_resources_fit_ten_observed_workers(self):
        ids = [f"t{i}" for i in range(10)]
        scopes = {f"w{i}": [("owner/repo", tid)] for i, tid in enumerate(ids)}
        result = plan([task(tid) for tid in ids], scopes)
        self.assertEqual(len(result["assignments"]), 10)
        self.assertEqual(len({a["workerId"] for a in result["assignments"]}), 10)
        self.assertEqual(result["execution"], "ADVISORY_ONLY")
