import unittest

from autopilot import multi_repo


def task(name, state="READY", deps=(), external=()):
    return {"id": name, "state": state, "dependsOn": list(deps),
            "acceptance": ["verified"], "evidence": ["proof"] if state == "DONE" else [],
            "externalDependsOn": list(external)}


def project(name, priority, tasks):
    return {"repository": name, "branch": "main", "priority": priority,
            "checkpoint": {"repository": name, "branch": "main", "head": "a"*40,
                           "tasks": tasks}}


def select_observed(projects, **kwargs):
    # Synthetic test fixture: observations supplied explicitly, never by production code.
    kwargs.setdefault("observed_heads", {p["repository"]: p["checkpoint"]["head"]
                                         for p in projects})
    return multi_repo.select_next(projects, **kwargs)


class MultiRepoTests(unittest.TestCase):
    def test_project_deadline_blocks_only_its_own_work(self):
        from autopilot.time_budget import start_budget
        expired = project("o/a", 100, [task("one")])
        live = project("o/b", 1, [task("two")])
        expired["checkpoint"]["timeBudget"] = start_budget("2026-12-12T10:00:00Z", minutes=1)
        now = "2026-12-12T10:01:00Z"
        self.assertEqual(select_observed([expired], observed_at=now)["action"], "TIME_END")
        self.assertEqual(select_observed([expired, live], observed_at=now)["repository"], "o/b")
        expired["checkpoint"]["tasks"][0]["state"] = "ACTIVE"
        self.assertEqual(select_observed([expired, live], observed_at=now),
                         {"action": "TIME_END", "repository": "o/a", "taskId": None})

    def test_missing_dependency_head_is_not_read_after_project_deadline(self):
        from autopilot.time_budget import start_budget
        prior = project("o/a", 1, [task("one", "DONE")])
        prior["checkpoint"]["timeBudget"] = start_budget("2026-12-12T10:00:00Z", minutes=1)
        dependent = project("o/b", 100, [task("two", external=["o/a#one"])])
        options = dict(confirmed_dependencies=["o/a#one"], observed_at="2026-12-12T10:01:00Z")
        gated = select_observed([prior, dependent], observed_heads={"o/b": "a"*40}, **options)
        self.assertEqual(gated["action"], "TIME_END")
        self.assertEqual(select_observed([prior, dependent], **options)["action"], "EXECUTE")

    def test_priority_and_rotation(self):
        projects = [project("o/a", 60, [task("one")]), project("o/b", 90, [task("two")]),
                    project("o/c", 90, [task("three")])]
        self.assertEqual(select_observed(projects)["repository"], "o/b")
        self.assertEqual(select_observed(projects, last_repository="o/b")["repository"], "o/c")

    def test_pending_ci_does_not_block_independent_project(self):
        projects = [project("o/a", 100, [task("one", "VERIFY")]),
                    project("o/b", 1, [task("two")])]
        self.assertEqual(select_observed(projects)["repository"], "o/b")
        self.assertEqual(select_observed(projects[:1])["action"], "VERIFY_REMOTE")

    def test_active_recovery_precedes_priority(self):
        projects = [project("o/a", 1, [task("one", "ACTIVE")]),
                    project("o/b", 100, [task("two")])]
        self.assertEqual(select_observed(projects)["action"], "RECONCILE_ACTIVE")
        self.assertEqual(select_observed(projects)["repository"], "o/a")

    def test_multiple_active_rejected(self):
        with self.assertRaises(ValueError):
            select_observed([project("o/a", 1, [task("one", "ACTIVE")]),
                                    project("o/b", 2, [task("two", "ACTIVE")])])

    def test_case_insensitive_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            select_observed([project("o/a", 1, []), project("O/A", 2, [])])

    def test_cross_repo_requires_done_and_fresh_proof(self):
        projects = [project("o/a", 1, [task("one", "DONE")]),
                    project("o/b", 100, [task("two", external=["o/a#one"])])]
        self.assertEqual(select_observed(projects)["action"], "BLOCKED")
        self.assertEqual(select_observed(projects, confirmed_dependencies={"o/a#one"})["repository"], "o/b")

    def test_cross_repo_cycle_rejected(self):
        projects = [project("o/a", 1, [task("one", external=["o/b#two"])]),
                    project("o/b", 100, [task("two", external=["o/a#one"])])]
        with self.assertRaises(ValueError):
            select_observed(projects)

    def test_cycle_spanning_local_and_external_edges_rejected(self):
        projects = [
            project("o/a", 1, [task("first", deps=["second"]),
                               task("second", external=["o/b#third"])]),
            project("o/b", 1, [task("third", external=["o/a#first"])]),
        ]
        with self.assertRaisesRegex(ValueError, "Dependency cycle"):
            select_observed(projects)

    def test_checkpoint_identity_mismatch_rejected(self):
        p = project("o/a", 1, [])
        p["checkpoint"]["repository"] = "o/other"
        with self.assertRaises(ValueError):
            select_observed([p])

    def test_complete_not_replayed(self):
        self.assertEqual(select_observed([project("o/a", 1, [task("one", "DONE")])])["action"], "COMPLETE")

    def test_stale_head_requires_reconciliation_before_selection(self):
        projects = [project("o/a", 100, [task("one")]), project("o/b", 1, [task("two")])]
        result = select_observed(projects, observed_heads={"o/a": "b"*40})
        self.assertEqual(result["action"], "RECONCILE_HEAD")
        self.assertEqual(result["repository"], "o/a")

    def test_no_project_scope_rejected(self):
        with self.assertRaises(ValueError):
            select_observed([])

    def test_unknown_dependency_rejected(self):
        with self.assertRaises(ValueError):
            select_observed([project("o/a", 1, [task("one", external=["o/b#two"])])])


    def test_single_repo_planner_does_not_bypass_external_dependency(self):
        from autopilot.checkpoint import plan_resume
        p = project("o/a", 1, [task("one", external=["o/b#two"])])
        self.assertEqual(plan_resume(p["checkpoint"], observed_head="a"*40)["action"], "BLOCKED")

    def test_confirmed_existing_operation_is_verified_not_replayed(self):
        p = project("o/a", 1, [task("one")])
        p["checkpoint"]["tasks"][0]["operationKey"] = "o/a:main:one"
        result = select_observed([p], confirmed_operations={"o/a:main:one"})
        self.assertEqual(result["action"], "VERIFY_EXISTING")

    def test_done_cannot_depend_on_unfinished_external_task(self):
        with self.assertRaises(ValueError):
            select_observed([project("o/a", 1, [task("one", "DONE", external=["o/b#two"])]),
                                    project("o/b", 1, [task("two")])])

    def test_pending_ci_protects_same_branch_from_new_writes(self):
        p = project("o/a", 1, [task("one", "VERIFY"), task("two")])
        self.assertEqual(select_observed([p])["action"], "VERIFY_REMOTE")

    def test_confirmed_later_ready_precedes_new_write_on_same_branch(self):
        p = project("o/a", 1, [task("new"), task("existing")])
        p["checkpoint"]["tasks"][1]["operationKey"] = "confirmed"
        self.assertEqual(select_observed([p], confirmed_operations={"confirmed"}),
                         {"action": "VERIFY_EXISTING", "repository": "o/a", "taskId": "existing"})

    def test_unconfirmed_external_dependency_does_not_skip_to_verification(self):
        a = project("o/a", 1, [task("one", "DONE")])
        b = project("o/b", 100, [task("new"), task("existing", external=["o/a#one"])])
        b["checkpoint"]["tasks"][1]["operationKey"] = "confirmed"
        p = select_observed([a,b], confirmed_operations={"confirmed"})
        self.assertEqual((p["action"],p["taskId"]),("EXECUTE","new"))

    def test_exhausted_ready_task_does_not_block_independent_project(self):
        a = project("o/a", 100, [{**task("old"), "attempts": 3}])
        b = project("o/b", 1, [{**task("new"), "attempts": 2}])
        self.assertEqual(select_observed([a,b]),
                         {"action": "EXECUTE", "repository": "o/b", "taskId": "new"})

    def test_exhausted_ready_only_is_blocked(self):
        a = project("o/a", 100, [{**task("old"), "attempts": 3}])
        self.assertEqual(select_observed([a])["action"], "BLOCKED")

    def test_exhausted_operation_still_verifies_existing_effect(self):
        a = project("o/a", 100, [{**task("old"), "attempts": 3, "operationKey": "known"}])
        self.assertEqual(select_observed([a], confirmed_operations=["known"])["action"],
                         "VERIFY_EXISTING")

class PortfolioFreshnessTests(unittest.TestCase):
    def test_ready_project_without_observed_head_requires_read(self):
        p = project("o/a", 1, [task("one")])
        self.assertEqual(multi_repo.select_next([p], observed_heads={}),
                         {"action": "OBSERVE_HEAD", "repository": "o/a", "taskId": None})

    def test_active_recovery_requires_current_head(self):
        p = project("o/a", 1, [task("one", "ACTIVE")])
        self.assertEqual(multi_repo.select_next([p])["action"], "OBSERVE_HEAD")

    def test_verification_requires_current_head(self):
        p = project("o/a", 1, [task("one", "VERIFY")])
        self.assertEqual(multi_repo.select_next([p])["action"], "OBSERVE_HEAD")

    def test_external_proof_requires_observed_source_head(self):
        a = project("o/a", 1, [task("one", "DONE")])
        b = project("o/b", 100, [task("two", external=["o/a#one"])])
        self.assertEqual(multi_repo.select_next([a,b], observed_heads={"o/b":"a"*40},
                         confirmed_dependencies={"o/a#one"}),
                         {"action": "OBSERVE_HEAD", "repository": "o/a", "taskId": None})

    def test_known_operation_requires_observed_target_head(self):
        p = project("o/a", 1, [{**task("one"), "operationKey":"known"}])
        self.assertEqual(multi_repo.select_next([p], confirmed_operations={"known"})["action"],
                         "OBSERVE_HEAD")

    def test_complete_requires_fresh_observations(self):
        p = project("o/a", 1, [task("one", "DONE")])
        self.assertEqual(multi_repo.select_next([p])["action"], "OBSERVE_HEAD")

    def test_independent_observed_project_can_proceed_while_other_verifies(self):
        a = project("o/a", 100, [task("one", "VERIFY")])
        b = project("o/b", 1, [task("two")])
        self.assertEqual(multi_repo.select_next([a,b], observed_heads={"o/b":"a"*40}),
                         {"action":"EXECUTE", "repository":"o/b", "taskId":"two"})


class KnownEffectFreshnessTests(unittest.TestCase):
    def fixtures(self):
        a = project("o/a", 1, [task("source", "DONE")])
        b = project("o/b", 100, [task("new"),
                    {**task("existing", external=["o/a#source"]), "operationKey": "known"}])
        return a, b

    def test_missing_source_head_protects_known_effect_branch(self):
        a, b = self.fixtures()
        result = multi_repo.select_next([a,b], observed_heads={"o/b":"a"*40},
                     confirmed_dependencies={"o/a#source"}, confirmed_operations={"known"})
        self.assertEqual(result, {"action":"OBSERVE_HEAD","repository":"o/a","taskId":None})

    def test_independent_project_can_run_while_known_effect_waits(self):
        a, b = self.fixtures()
        c = project("o/c", 10, [task("independent")])
        result = multi_repo.select_next([a,b,c], observed_heads={"o/b":"a"*40,"o/c":"a"*40},
                     confirmed_dependencies={"o/a#source"}, confirmed_operations={"known"})
        self.assertEqual(result, {"action":"EXECUTE","repository":"o/c","taskId":"independent"})

    def test_fresh_source_head_resumes_verification_not_new_write(self):
        a, b = self.fixtures()
        result = select_observed([a,b], confirmed_dependencies={"o/a#source"},
                                 confirmed_operations={"known"})
        self.assertEqual(result, {"action":"VERIFY_EXISTING","repository":"o/b","taskId":"existing"})

    def test_verify_cannot_depend_on_unfinished_external_task(self):
        for state in ("READY", "ACTIVE", "VERIFY", "BLOCKED"):
            with self.subTest(state=state), self.assertRaises(ValueError):
                select_observed([project("o/a", 1, [task("one", "VERIFY", external=["o/b#two"])]),
                                 project("o/b", 1, [task("two", state)])])
