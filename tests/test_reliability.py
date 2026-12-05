"""Regression tests for recovery and integrity boundaries."""
import tempfile
import unittest
from pathlib import Path
from copy import deepcopy

from autopilot.checkpoint import validate_checkpoint, plan_resume, save_checkpoint_file, load_checkpoint_file
from autopilot.multi_repo import select_next


def task(name="one", **kwargs):
    return {"id": name, "state": "READY", "dependsOn": [],
            "acceptance": ["verified"], "evidence": [], **kwargs}


def checkpoint(repo="o/a", tasks=None, **kwargs):
    return {"version": 1, "repository": repo, "branch": "main",
            "head": "a" * 40, "tasks": [task()] if tasks is None else tasks, **kwargs}


def project(repo, tasks):
    return {"repository": repo, "branch": "main", "priority": 50,
            "checkpoint": checkpoint(repo, tasks)}


class ReliabilityTests(unittest.TestCase):
    def test_external_dependencies_must_be_well_formed(self):
        for value in (None, "", {}, [""], ["bad"], ["O/B#one"],
                      ["o/b#one", "o/b#one"], ["o/a#one"], ["o/b#one#two"]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_checkpoint(checkpoint(tasks=[task(externalDependsOn=value)]))

    def test_missing_external_dependency_field_remains_compatible(self):
        self.assertEqual(plan_resume(checkpoint(), observed_head="a"*40)["action"], "EXECUTE")

    def test_malformed_external_dependency_cannot_allow_execution(self):
        with self.assertRaises(ValueError):
            plan_resume(checkpoint(tasks=[task(externalDependsOn=None)]))

    def test_duplicate_operation_keys_across_repositories_rejected(self):
        a = project("o/a", [task(operationKey="same")])
        b = project("o/b", [task(operationKey="same")])
        with self.assertRaises(ValueError):
            select_next([a, b], confirmed_operations={"same"})

    def test_distinct_global_keys_allow_verification(self):
        a = project("o/a", [task(operationKey="o/a:main:one")])
        b = project("o/b", [task(operationKey="o/b:main:one")])
        self.assertEqual(select_next([a, b], observed_heads={"o/a":"a"*40, "o/b":"a"*40},
                                     confirmed_operations={"o/a:main:one"})["action"],
                         "VERIFY_EXISTING")

    def test_active_task_cannot_depend_on_unfinished_local_task(self):
        with self.assertRaises(ValueError):
            validate_checkpoint(checkpoint(tasks=[task("a"), task("b", state="ACTIVE", dependsOn=["a"])]))

    def test_active_task_cannot_depend_on_unfinished_external_task(self):
        a = project("o/a", [task()])
        b = project("o/b", [task(state="ACTIVE", externalDependsOn=["o/a#one"])])
        with self.assertRaises(ValueError):
            select_next([a, b])

    def test_verify_task_cannot_depend_on_unfinished_local_task(self):
        with self.assertRaises(ValueError):
            validate_checkpoint(checkpoint(tasks=[task("a"), task("b", state="VERIFY", dependsOn=["a"])]))

    def test_explicit_malformed_identity_rejected(self):
        for field, value in (("repository", "bad"), ("branch", ""), ("head", "wrong"), ("version", True)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_checkpoint(checkpoint(**{field: value}))

    def test_local_checkpoint_identity_cannot_change(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            original = checkpoint()
            save_checkpoint_file(original, path)
            for field, value in (("repository", "o/b"), ("branch", "other")):
                new = deepcopy(original)
                new.update(checkpointRevision=1, **{field: value})
                with self.subTest(field=field), self.assertRaises(ValueError):
                    save_checkpoint_file(new, path, expected_revision=0)
                self.assertEqual(load_checkpoint_file(path), original)

    def test_local_head_can_advance(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            original = checkpoint()
            save_checkpoint_file(original, path)
            new = {**original, "head": "b" * 40, "checkpointRevision": 1}
            save_checkpoint_file(new, path, expected_revision=0)
            self.assertEqual(load_checkpoint_file(path), new)

    def test_duplicate_json_keys_rejected_on_disk(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            path.write_text('{"tasks": [], "tasks": []}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_checkpoint_file(path)


    def test_confirmed_later_ready_precedes_new_write(self):
        cp = checkpoint(tasks=[task("new"), task("existing", operationKey="confirmed")])
        self.assertEqual(plan_resume(cp, observed_head="a"*40,
                                    confirmed_operations={"confirmed"}),
                         {"action": "VERIFY_EXISTING", "taskId": "existing"})


    def test_existing_time_budget_cannot_be_reset_or_removed(self):
        from autopilot.time_budget import start_budget
        start = "2026-12-03T13:00:00Z"
        budget = start_budget(start, minutes=10)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            original = checkpoint(timeBudget=budget)
            save_checkpoint_file(original, path)
            for replacement in (None, start_budget(start, minutes=15),
                                start_budget("2026-12-03T13:01:00Z", minutes=9)):
                updated = deepcopy(original)
                updated["checkpointRevision"] = 1
                if replacement is None:
                    del updated["timeBudget"]
                else:
                    updated["timeBudget"] = replacement
                with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                    save_checkpoint_file(updated, path, expected_revision=0)
                self.assertEqual(load_checkpoint_file(path), original)

    def test_saved_clock_observation_cannot_regress(self):
        from autopilot.time_budget import start_budget, observe_budget
        budget = start_budget("2026-12-03T13:00:00Z", minutes=10)
        current = observe_budget(budget, "2026-12-03T13:04:00Z")["budget"]
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            original = checkpoint(timeBudget=current)
            save_checkpoint_file(original, path)
            updated = {**original, "checkpointRevision": 1, "timeBudget": budget}
            with self.assertRaises(ValueError):
                save_checkpoint_file(updated, path, expected_revision=0)
            self.assertEqual(load_checkpoint_file(path), original)

    def test_saved_clock_observation_can_advance(self):
        from autopilot.time_budget import start_budget, observe_budget
        budget = start_budget("2026-12-03T13:00:00Z", minutes=10)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            original = checkpoint(timeBudget=budget)
            save_checkpoint_file(original, path)
            updated = {**original, "checkpointRevision": 1,
                "timeBudget": observe_budget(budget, "2026-12-03T13:04:00Z")["budget"]}
            save_checkpoint_file(updated, path, expected_revision=0)
            self.assertEqual(load_checkpoint_file(path), updated)


    def test_existing_operation_key_cannot_change_or_disappear(self):
        for key in ("new-key", None):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as root:
                path = Path(root) / "checkpoint.json"
                original = checkpoint(tasks=[task(operationKey="stable", attempts=2)])
                save_checkpoint_file(original, path)
                updated = deepcopy(original)
                updated["checkpointRevision"] = 1
                if key is None:
                    del updated["tasks"][0]["operationKey"]
                else:
                    updated["tasks"][0]["operationKey"] = key
                with self.assertRaises(ValueError):
                    save_checkpoint_file(updated, path, expected_revision=0)
                self.assertEqual(load_checkpoint_file(path), original)

    def test_attempt_counter_cannot_decrease_or_disappear(self):
        for attempts in (1, 0, None):
            with self.subTest(attempts=attempts), tempfile.TemporaryDirectory() as root:
                path = Path(root) / "checkpoint.json"
                original = checkpoint(tasks=[task(operationKey="stable", attempts=2)])
                save_checkpoint_file(original, path)
                updated = deepcopy(original)
                updated["checkpointRevision"] = 1
                if attempts is None:
                    del updated["tasks"][0]["attempts"]
                else:
                    updated["tasks"][0]["attempts"] = attempts
                with self.assertRaises(ValueError):
                    save_checkpoint_file(updated, path, expected_revision=0)
                self.assertEqual(load_checkpoint_file(path), original)

    def test_started_or_completed_task_cannot_be_removed_on_resume(self):
        for state in ("ACTIVE", "VERIFY", "DONE"):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as root:
                path = Path(root) / "checkpoint.json"
                original = checkpoint(tasks=[task(state=state, evidence=["verified"] if state=="DONE" else [])])
                save_checkpoint_file(original, path)
                updated = {**original, "checkpointRevision": 1, "tasks": []}
                with self.assertRaises(ValueError):
                    save_checkpoint_file(updated, path, expected_revision=0)
                self.assertEqual(load_checkpoint_file(path), original)

    def test_retry_evidence_cannot_be_removed_with_ready_task(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            original = checkpoint(tasks=[task(operationKey="stable", attempts=2)])
            save_checkpoint_file(original, path)
            updated = {**original, "checkpointRevision": 1, "tasks": []}
            with self.assertRaises(ValueError):
                save_checkpoint_file(updated, path, expected_revision=0)

    def test_attempt_counter_can_advance_and_queue_can_grow(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            original = checkpoint(tasks=[task(operationKey="stable", attempts=2)])
            save_checkpoint_file(original, path)
            updated = deepcopy(original)
            updated["checkpointRevision"] = 1
            updated["tasks"][0]["attempts"] = 3
            updated["tasks"].append(task("new"))
            save_checkpoint_file(updated, path, expected_revision=0)
            self.assertEqual(load_checkpoint_file(path), updated)


    def test_completed_task_cannot_be_requeued(self):
        for state in ("READY", "ACTIVE", "VERIFY", "BLOCKED"):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as root:
                path = Path(root) / "checkpoint.json"
                original = checkpoint(tasks=[task(state="DONE", evidence=["verified"])])
                save_checkpoint_file(original, path)
                updated = deepcopy(original)
                updated["checkpointRevision"] = 1
                updated["tasks"][0]["state"] = state
                with self.assertRaises(ValueError):
                    save_checkpoint_file(updated, path, expected_revision=0)
                self.assertEqual(load_checkpoint_file(path), original)

    def test_completed_task_evidence_cannot_be_replaced(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            original = checkpoint(tasks=[task(state="DONE", evidence=["verified"])])
            save_checkpoint_file(original, path)
            updated = deepcopy(original)
            updated["checkpointRevision"] = 1
            updated["tasks"][0]["evidence"] = ["different evidence"]
            with self.assertRaises(ValueError):
                save_checkpoint_file(updated, path, expected_revision=0)
            self.assertEqual(load_checkpoint_file(path), original)

    def test_completed_commit_cannot_be_replaced_or_removed(self):
        for sha in ("b"*40, None):
            with self.subTest(sha=sha), tempfile.TemporaryDirectory() as root:
                path = Path(root) / "checkpoint.json"
                original = checkpoint(tasks=[task(state="DONE", evidence=["verified"], commitSha="a"*40)])
                save_checkpoint_file(original, path)
                updated = deepcopy(original)
                updated["checkpointRevision"] = 1
                if sha is None:
                    del updated["tasks"][0]["commitSha"]
                else:
                    updated["tasks"][0]["commitSha"] = sha
                with self.assertRaises(ValueError):
                    save_checkpoint_file(updated, path, expected_revision=0)
                self.assertEqual(load_checkpoint_file(path), original)

    def test_completed_acceptance_cannot_be_redefined(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            original = checkpoint(tasks=[task(state="DONE", evidence=["verified"])])
            save_checkpoint_file(original, path)
            updated = deepcopy(original)
            updated["checkpointRevision"] = 1
            updated["tasks"][0]["acceptance"] = ["different criterion"]
            with self.assertRaises(ValueError):
                save_checkpoint_file(updated, path, expected_revision=0)

    def test_completed_evidence_can_be_extended_and_repair_appended(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            original = checkpoint(tasks=[task(state="DONE", evidence=["verified"], commitSha="a"*40)])
            save_checkpoint_file(original, path)
            updated = deepcopy(original)
            updated["checkpointRevision"] = 1
            updated["tasks"][0]["evidence"].append("new readback")
            updated["tasks"].append(task("repair", dependsOn=["one"]))
            save_checkpoint_file(updated, path, expected_revision=0)
            self.assertEqual(load_checkpoint_file(path), updated)


    def test_resume_skips_exhausted_ready_task(self):
        cp = checkpoint(tasks=[task("old", attempts=3), task("new", attempts=2)])
        self.assertEqual(plan_resume(cp, observed_head="a"*40), {"action": "EXECUTE", "taskId": "new"})

    def test_resume_blocks_if_only_exhausted_ready_tasks(self):
        cp = checkpoint(tasks=[task(attempts=3)])
        self.assertEqual(plan_resume(cp, observed_head="a"*40)["action"], "BLOCKED")

    def test_resume_verifies_known_effect_after_retry_exhaustion(self):
        cp = checkpoint(tasks=[task(attempts=3, operationKey="known")])
        self.assertEqual(plan_resume(cp, observed_head="a"*40, confirmed_operations=["known"])["action"],
                         "VERIFY_EXISTING")


    def test_scoped_resume_requires_fresh_head_before_any_action(self):
        for state in ("READY", "ACTIVE", "VERIFY", "BLOCKED"):
            with self.subTest(state=state):
                cp = checkpoint(tasks=[task(state=state)])
                self.assertEqual(plan_resume(cp)["action"], "OBSERVE_HEAD")

    def test_legacy_partial_resume_remains_compatible(self):
        self.assertEqual(plan_resume({"tasks": [task()]})["action"], "EXECUTE")

    def test_dot_repository_segments_rejected(self):
        for repo in ("./r", "o/..", "../r"):
            with self.subTest(repo=repo), self.assertRaises(ValueError):
                validate_checkpoint(checkpoint(repo=repo))

    def test_nonfinite_json_rejected_on_disk(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as root:
                path = Path(root) / "checkpoint.json"
                path.write_text('{"tasks": [], "extra": ' + value + '}', encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_checkpoint_file(path)


    def test_checkpoint_syncs_directory_after_file_and_replace(self):
        import os
        import stat
        from unittest.mock import patch
        actual_fsync = os.fsync
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            events = []
            def sync(fd):
                directory = stat.S_ISDIR(os.fstat(fd).st_mode)
                events.append("directory" if directory else "file")
                if directory:
                    self.assertTrue(path.is_file())
                    self.assertEqual(load_checkpoint_file(path), checkpoint())
                actual_fsync(fd)
            with patch("autopilot.checkpoint.os.fsync", side_effect=sync):
                save_checkpoint_file(checkpoint(), path)
            self.assertEqual(events, ["file", "directory"])

    def test_directory_sync_failure_is_not_reported_as_success(self):
        import os
        import stat
        from unittest.mock import patch
        actual_fsync = os.fsync
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "checkpoint.json"
            original = checkpoint()
            save_checkpoint_file(original, path)
            updated = {**original, "checkpointRevision": 1}
            def sync(fd):
                if stat.S_ISDIR(os.fstat(fd).st_mode):
                    raise OSError("directory sync failed")
                actual_fsync(fd)
            with patch("autopilot.checkpoint.os.fsync", side_effect=sync):
                with self.assertRaisesRegex(OSError, "directory sync failed"):
                    save_checkpoint_file(updated, path, expected_revision=0)
            # Replace already happened; reconcile the observed revision instead
            # of assuming no write or replaying the old CAS.
            self.assertEqual(load_checkpoint_file(path), updated)
            with self.assertRaisesRegex(ValueError, "Stale checkpoint revision"):
                save_checkpoint_file(updated, path, expected_revision=0)

if __name__ == "__main__":
    unittest.main()
