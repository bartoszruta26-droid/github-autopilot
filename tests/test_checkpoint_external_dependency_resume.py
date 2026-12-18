"""An operation receipt is not evidence that an external dependency completed."""
from copy import deepcopy
import unittest

from autopilot.checkpoint import plan_resume

HEAD = "a" * 40


def task(name, **changes):
    return {"id": name, "state": "READY", "dependsOn": [],
            "acceptance": ["fixture review"], "evidence": [], **changes}


class ExternalDependencyResumeTest(unittest.TestCase):
    def test_receipt_does_not_override_an_unresolved_external_dependency(self):
        held = task("dependent", operationKey="fixture-receipt",
                    externalDependsOn=["example/other#prerequisite"])
        independent = task("independent")
        queue = {"head": HEAD, "repository": "example/local", "tasks": [held, independent]}
        before = deepcopy(queue)
        for confirmed in ([], ["fixture-receipt"]):
            with self.subTest(confirmed=confirmed):
                self.assertEqual(plan_resume(queue, HEAD, confirmed),
                                 {"action": "EXECUTE", "taskId": "independent"})
                self.assertEqual(queue, before)
                self.assertEqual(plan_resume({**queue, "tasks": [held]}, HEAD, confirmed),
                                 {"action": "BLOCKED", "taskId": None})

    def test_same_receipt_can_route_to_verification_without_an_external_dependency(self):
        queue = {"head": HEAD, "repository": "example/local",
                 "tasks": [task("already-observed", operationKey="fixture-receipt",
                                externalDependsOn=[]), task("independent")]}
        self.assertEqual(plan_resume(queue, HEAD, ["fixture-receipt"]),
                         {"action": "VERIFY_EXISTING", "taskId": "already-observed"})


if __name__ == "__main__":
    unittest.main()
