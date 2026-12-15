"""Advisory queue ranking on exact time-budget boundaries."""
from pathlib import Path
import tempfile
import unittest

from autopilot.local_coordinator import LocalCoordinator


class SerialPlanBudgetTests(unittest.TestCase):
    def test_exact_fit_wins_over_higher_priority_and_keeps_fifo_tie(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalCoordinator(Path(directory) / "queue.sqlite")
            who = dict(worker_id="worker", authorized=True)
            session = store.register_session(
                repository="example/docs", branch="dev", session_id="review", **who)
            head = "a" * 40

            def add(name):
                return store.register_task(session, task_id=name, operation_key=f"op-{name}",
                                           head=head, **who)["taskKey"]

            first, second, too_long = (add(name) for name in ("z-first", "a-second", "long"))
            priorities = {too_long: 100, second: 25, first: 25}
            estimates = {too_long: 9, second: 8, first: 8}
            for remaining, expected in ((10, first), (11, too_long)):
                with self.subTest(remaining=remaining):
                    plan = store.plan_next(session, observed_head=head, **who,
                                           priorities=priorities, estimates=estimates,
                                           remaining_seconds=remaining, reserve_seconds=2)
                    self.assertEqual(plan["action"], "CLAIM_CANDIDATE")
                    self.assertEqual(plan["task"]["taskKey"], expected)
                    self.assertEqual(plan["excluded"], {too_long: "TIME_FIT"} if remaining == 10 else {})

            self.assertEqual(store.dashboard(session, **who)["states"]["READY"], 3)
