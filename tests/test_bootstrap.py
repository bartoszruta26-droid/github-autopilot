"""Bootstrap and evidence-reuse regression tests."""
import unittest
from autopilot.bootstrap import bootstrap_mode, immutable_read_key
from autopilot.checkpoint import validate_dependencies

SHA = "a" * 40


class BootstrapTests(unittest.TestCase):
    def mode(self, **kw):
        return bootstrap_mode(**{"github_available": True, "repo_access": True, **kw})

    def test_native_requires_observed_skill_version(self):
        self.assertEqual(self.mode(native_version="0.26.0")["mode"], "NATIVE")
        self.assertEqual(self.mode()["mode"], "BLOCKED")

    def test_catalog_or_name_is_not_version_evidence(self):
        for value in ("@autopilot", "installed", "unknown", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.mode(native_version=value)

    def test_fallback_requires_explicit_scope_and_immutable_source(self):
        self.assertEqual(self.mode(fallback_version="0.27.0", fallback_sha=SHA)["mode"], "BLOCKED")
        self.assertEqual(self.mode(fallback_version="0.27.0", fallback_authorized=True)["mode"], "BLOCKED")
        decision = self.mode(fallback_version="0.27.0", fallback_sha=SHA, fallback_authorized=True)
        self.assertEqual(decision["mode"], "FALLBACK")
        self.assertEqual(decision["sourceSha"], SHA)

    def test_native_preferred_when_both_are_observed(self):
        decision = self.mode(native_version="0.26.0", fallback_version="0.27.0",
                             fallback_sha=SHA, fallback_authorized=True)
        self.assertEqual(decision["mode"], "NATIVE")
        self.assertEqual(decision["version"], "0.26.0")

    def test_missing_github_or_scope_blocks_even_native(self):
        for field in ("github_available", "repo_access"):
            with self.subTest(field=field):
                self.assertEqual(self.mode(native_version="0.26.0", **{field: False})["mode"], "BLOCKED")

    def test_flags_are_strict_booleans(self):
        with self.assertRaises(ValueError):
            self.mode(github_available="true")

    def test_mutable_source_is_not_fallback_evidence(self):
        with self.assertRaises(ValueError):
            self.mode(fallback_sha="main", fallback_authorized=True, fallback_version="0.27.0")

    def test_read_key_includes_repo_sha_path(self):
        key = immutable_read_key("o/a", SHA, "README.md")
        self.assertEqual(key, immutable_read_key("O/A", SHA, "README.md"))
        self.assertNotEqual(key, immutable_read_key("o/b", SHA, "README.md"))
        self.assertNotEqual(key, immutable_read_key("o/a", "b"*40, "README.md"))
        self.assertNotEqual(key, immutable_read_key("o/a", SHA, "other.md"))

    def test_mutable_or_unsafe_paths_cannot_be_cached(self):
        for ref, path in (("main", "README.md"), (SHA, "../README.md"),
                          (SHA, "/README.md"), (SHA, "a//b"), (SHA, "a/./b"),
                          (SHA, "a\\b"), (SHA, "")):
            with self.subTest(ref=ref, path=path), self.assertRaises(ValueError):
                immutable_read_key("o/a", ref, path)

    def test_long_dependency_chain_and_fanout(self):
        tasks = [{"id": str(i), "dependsOn": [str(i-1)] if i else []} for i in range(5000)]
        tasks += [{"id": "leaf" + str(i), "dependsOn": ["4999"]} for i in range(50)]
        self.assertEqual(len(validate_dependencies(tasks)), 5050)

    def test_dependency_chain_lookup_cost_grows_linearly(self):
        # Count lookups instead of relying on the speed of the test machine.
        class TaskId(str):
            lookups = 0

            def __hash__(self):
                TaskId.lookups += 1
                return super().__hash__()

        def lookups_for_chain(length):
            ids = [TaskId(str(i)) for i in range(length)]
            tasks = [{"id": key, "dependsOn": [ids[i - 1]] if i else []}
                     for i, key in enumerate(ids)]
            TaskId.lookups = 0
            validate_dependencies(tasks)
            return TaskId.lookups

        short = lookups_for_chain(128)
        self.assertLess(lookups_for_chain(256), 3 * short)

    def test_cycle_with_independent_task_rejected(self):
        with self.assertRaises(ValueError):
            validate_dependencies([{"id": "a", "dependsOn": ["b"]},
                                   {"id": "b", "dependsOn": ["a"]},
                                   {"id": "c", "dependsOn": []}])

    def test_native_prerelease_preserves_exact_version(self):
        for version in ("0.39.5-7", "0.40.0-rc.1", "1.0.0+build.9", "1.0.0-beta.2+build.9"):
            with self.subTest(version=version):
                decision = self.mode(native_version=version)
                self.assertEqual(decision["mode"], "NATIVE")
                self.assertEqual(decision["version"], version)

    def test_fallback_prerelease_requires_pinned_sha_and_authority(self):
        version = "0.39.5-7"
        self.assertEqual(self.mode(fallback_version=version, fallback_sha=SHA)["mode"], "BLOCKED")
        decision = self.mode(fallback_version=version, fallback_sha=SHA, fallback_authorized=True)
        self.assertEqual(decision["mode"], "FALLBACK")
        self.assertEqual(decision["version"], version)
        self.assertEqual(decision["sourceSha"], SHA)

    def test_invalid_semver_is_not_version_evidence(self):
        for value in ("00.39.5", "0.039.5", "0.39.05", "0.39.5-", "0.39.5-07",
                      "0.39.5-rc..1", "0.39.5+", "v0.39.5", "0.39.5-7\n", "０.39.5"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.mode(native_version=value)
