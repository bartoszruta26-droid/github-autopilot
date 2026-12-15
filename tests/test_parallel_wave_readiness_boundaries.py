"""Check readiness and advisory budget cutoffs in both priority paths."""
import unittest

from autopilot.parallel_wave import plan_wave


def entry(task_id, priority, **overrides):
    return {"taskId": task_id, "repository": "Example/Fixture",
            "branch": task_id, "head": "a" * 40, "observedHead": "a" * 40,
            "dependenciesVerified": True, "priority": priority, **overrides}


class ReadinessBoundaryTests(unittest.TestCase):
    def test_high_priority_unready_items_do_not_spend_the_only_start(self):
        # Exercise the two implementations on either side of the sort threshold.
        for count in (255, 256):
            with self.subTest(count=count):
                tasks = [entry("fits-exactly", 40), entry("later", 39),
                         entry("not-ready", 99, dependenciesVerified=False),
                         entry("stale", 100, observedHead="b" * 40),
                         entry("one-over", 98)]
                tasks.extend(entry(f"extra-{i}", 0) for i in range(count - len(tasks)))
                result = plan_wave(
                    tasks,
                    [{"workerId": "fixture", "authorized": True, "available": True}],
                    authorized=True, max_parallel=1, remaining_starts=1,
                    remaining_seconds=20, reserve_seconds=5,
                    estimates={"fits-exactly": 15, "later": 1, "one-over": 16},
                )
                self.assertEqual(result["execution"], "ADVISORY_ONLY")
                self.assertEqual([row["taskId"] for row in result["assignments"]],
                                 ["fits-exactly"])
                self.assertEqual(
                    {key: result["deferred"][key]
                     for key in ("stale", "not-ready", "one-over", "later")},
                    {"stale": "HEAD_CHANGED", "not-ready": "DEPENDENCY_UNVERIFIED",
                     "one-over": "TIME_FIT", "later": "START_LIMIT"},
                )


if __name__ == "__main__":
    unittest.main()
