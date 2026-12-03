import unittest
from autopilot.work_orchestration import (
    julia_gateway, work_orchestrator, work_dispatcher, work_monitor, work_recovery,
)

HEAD = "a" * 40
NEW = "b" * 40

def order(**changes):
    return dict(orderId="J1", sessionId="session-a", taskId="T1",
                operationKey="repo:dev:T1", repository="owner/repo", branch="dev",
                head=HEAD, revision=1, scope="fix UI", criteria=["test UI"], **changes)

def ready():
    return work_orchestrator(julia_gateway(order(), authorized=True))

def pending():
    return work_dispatcher(ready(), authorized=True, native_available=True,
                           julia_available=True, confirmation_required=False)

def observed(p, status="RUNNING", **extra):
    return dict(operationKey=p["operationKey"], sessionId=p["sessionId"],
                orderId=p["orderId"], taskId=p["taskId"], revision=p["revision"],
                repository=p["repository"], branch=p["branch"], head=p["head"],
                workId="W1", status=status, attempt=p["attempts"], **extra)

class OrchestrationTests(unittest.TestCase):
    def test_gateway_denied(self):
        with self.assertRaises(PermissionError):
            julia_gateway(order(), authorized=False)

    def test_gateway_requires_exact_bool(self):
        with self.assertRaises(ValueError):
            julia_gateway(order(), authorized=1)

    def test_ready_is_not_dispatched(self):
        self.assertEqual(ready()["state"], "HANDOFF_READY")

    def test_native_dispatch_intent_not_claim(self):
        p = pending()
        self.assertEqual(p["state"], "DISPATCH_PENDING")
        self.assertEqual(p["route"], "NATIVE_WORK")
        self.assertIsNone(p["workId"])

    def test_julia_delegation_fallback(self):
        p = work_dispatcher(ready(), authorized=True, native_available=False,
                            julia_available=True, confirmation_required=False)
        self.assertEqual(p["route"], "JULIA_DELEGATION")

    def test_manual_handoff_without_capability(self):
        p = work_dispatcher(ready(), authorized=True, native_available=False,
                            julia_available=False, confirmation_required=False)
        self.assertEqual(p["state"], "HANDOFF_READY")

    def test_confirmation_gate(self):
        p = work_dispatcher(ready(), authorized=True, native_available=True,
                            julia_available=True, confirmation_required=True)
        self.assertEqual(p["state"], "AWAIT_PLATFORM_CONFIRMATION")

    def test_no_duplicate_dispatch(self):
        p = pending()
        self.assertEqual(work_dispatcher(p, authorized=True, native_available=True,
                         julia_available=True, confirmation_required=False), p)

    def test_running_requires_correlated_id(self):
        p = pending()
        self.assertEqual(work_monitor(p, observed(p))["state"], "RUNNING")
        invalid = observed(p)
        invalid["sessionId"] = "other"
        self.assertEqual(work_monitor(p, invalid), p)

    def test_success_requires_independent_verification(self):
        p = pending()
        o = observed(p, "SUCCEEDED", resultHead=NEW)
        v = work_monitor(p, o)
        self.assertEqual(v["state"], "VERIFY_PENDING")
        self.assertEqual(work_monitor(v, o, verified_head=NEW,
                         criteria_verified=True)["state"], "VERIFIED")

    def test_wrong_head_not_verified(self):
        p = pending()
        o = observed(p, "SUCCEEDED", resultHead=NEW)
        self.assertEqual(work_monitor(p, o, verified_head=HEAD,
                         criteria_verified=True)["state"], "VERIFY_PENDING")

    def test_unknown_effect_never_retries(self):
        p = pending()
        self.assertEqual(work_recovery(p, effect="UNKNOWN", authorized=True), p)

    def test_retry_only_after_confirmed_absence(self):
        p = pending()
        r = work_recovery(p, effect="ABSENT", authorized=True)
        self.assertEqual(r["state"], "HANDOFF_READY")
        self.assertEqual(r["operationKey"], p["operationKey"])
        self.assertEqual(r["attempts"], 1)

    def test_running_not_retried_on_absence(self):
        p = work_monitor(pending(), observed(pending()))
        self.assertEqual(work_recovery(p, effect="ABSENT", authorized=True), p)

    def test_stale_attempt_cannot_bind(self):
        first = pending()
        p = work_dispatcher(work_recovery(first, effect="ABSENT", authorized=True),
                            authorized=True, native_available=True, julia_available=False,
                            confirmation_required=False)
        self.assertEqual(work_monitor(p, observed(first)), p)

    def test_retry_limit(self):
        p = ready()
        for _ in range(3):
            p = work_dispatcher(p, authorized=True, native_available=True,
                                julia_available=False, confirmation_required=False)
            p = work_recovery(p, effect="ABSENT", authorized=True)
        self.assertEqual(p["state"], "BLOCKED")
        self.assertEqual(p["attempts"], 3)

if __name__ == "__main__":
    unittest.main()
