"""Local positive cases; neither a Chat host test nor a GitHub integration test."""
import unittest

from autopilot.host_routing import route_operation
from autopilot.repository_bridge import (
    CENTRAL_SOURCE, bind_chat_scope, plan_repository_bootstrap, resolve_chat_target,
)


class RepositoryPositiveMatrix(unittest.TestCase):
    def test_two_current_chats_keep_independent_repository_contexts(self):
        for repo, branch, session, head in (
            ("sample/course", "draft", "run-course", "a" * 40),
            ("sample/monitor", "offline", "run-monitor", "c" * 40),
        ):
            with self.subTest(repository=repo):
                scope = dict(repository=repo, branch=branch, session_id=session,
                             observed_head=head, authorized=True)
                first = bind_chat_scope(**scope)
                self.assertEqual(first["action"], "INITIALIZE")
                checkpoint = dict(repository=repo, branch=branch, sessionId=session,
                                  head=head, tasks=[])
                second = bind_chat_scope(**scope, checkpoint=checkpoint)
                self.assertEqual(second["action"], "RESUME")
                self.assertEqual(second["stateKey"], first["stateKey"])
                self.assertFalse(second["executionVerified"])
                self.assertEqual(second["observedHead"], head)
        first = bind_chat_scope(repository="sample/course", branch="draft",
                                session_id="run-course", observed_head="a" * 40,
                                authorized=True)
        other = bind_chat_scope(repository="sample/monitor", branch="offline",
                                session_id="run-monitor", observed_head="c" * 40,
                                authorized=True)
        self.assertNotEqual(first["stateKey"], other["stateKey"])

    def test_identical_target_with_new_logical_run_has_a_separate_state_key(self):
        scope = dict(repository="Sample/Course", branch="draft", observed_head="a" * 40,
                     authorized=True)
        a = bind_chat_scope(session_id="run-a", **scope)
        b = bind_chat_scope(session_id="run-b", **scope)
        self.assertEqual(a["repository"], b["repository"])
        self.assertEqual(a["branch"], b["branch"])
        self.assertNotEqual(a["stateKey"], b["stateKey"])

    def test_read_only_plan_can_use_either_instruction_source_without_moving_target(self):
        base = dict(target_repository="sample/monitor", target_head="c" * 40,
                    entries=[], github_available=True, repo_access=True)
        native = plan_repository_bootstrap(native_version="0.43.3-6.11", **base)
        fallback = plan_repository_bootstrap(fallback_repository=CENTRAL_SOURCE,
                    fallback_sha="b" * 40, fallback_version="0.43.3-6.11",
                    fallback_authorized=True, **base)
        self.assertEqual((native["mode"], fallback["mode"]), ("NATIVE", "FALLBACK"))
        self.assertEqual(fallback["sourceRepo"], CENTRAL_SOURCE)
        self.assertEqual(fallback["sourceSha"], "b" * 40)
        for plan in (native, fallback):
            self.assertEqual(plan["targetRepo"], "sample/monitor")
            self.assertEqual(plan["targetHead"], "c" * 40)
            self.assertFalse(plan["executionVerified"])
        for observed_host in ("CHAT", "WORK"):
            with self.subTest(host=observed_host):
                route = route_operation(host=observed_host, host_observed=True,
                    operation="repo.read", authorized=True, direct_available=True,
                    direct_sufficient=True, direct_provider="GitHub")
                self.assertEqual((route["host"], route["action"]), (observed_host, "DIRECT"))

    def test_exact_repository_listing_does_not_claim_access_or_switch_bootstrap_target(self):
        names = ["Example/Lessons", "Example/Lessons-archive", "Other/Lessons"]
        selection = resolve_chat_target("Lessons", names, owner="Example", complete=True)
        self.assertEqual(selection["repository"], "Example/Lessons")
        self.assertEqual(selection["action"], "VERIFY_TARGET_ACCESS")
        self.assertFalse(selection["accessVerified"])

        observed = "e" * 40  # independently supplied by the test's synthetic host
        plan = plan_repository_bootstrap(
            target_repository=selection["repository"], target_head=observed, entries=[],
            native_version="0.43.3-6.11", github_available=True, repo_access=True,
        )
        self.assertEqual(plan["targetRepo"], "example/lessons")
        self.assertEqual(plan["targetHead"], observed)
        self.assertEqual(plan["adapter"]["status"], "ADAPTER_ABSENT")
        self.assertFalse(plan["executionVerified"])

    def test_same_chat_keeps_scope_when_observed_head_requires_reconciliation(self):
        target = dict(repository="example/lessons", branch="draft", session_id="run-lessons",
                      authorized=True)
        initial = bind_chat_scope(**target, observed_head="e" * 40)
        checkpoint = dict(repository="example/lessons", branch="draft", sessionId="run-lessons",
                          head="e" * 40, tasks=[])
        pending = bind_chat_scope(**target, checkpoint=checkpoint, observed_head="f" * 40)
        self.assertEqual(pending["action"], "RECONCILE_HEAD")
        self.assertEqual(pending["stateKey"], initial["stateKey"])
        self.assertEqual(pending["observedHead"], "f" * 40)
        self.assertEqual(checkpoint["head"], "e" * 40)
        self.assertFalse(pending["executionVerified"])


if __name__ == "__main__":
    unittest.main()
