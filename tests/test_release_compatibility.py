"""Regression checks for the released profile preservation gate."""
import json
import unittest
from pathlib import Path
from autopilot.release_compatibility import (evaluate, MANIFEST, COMPAT, CONTRACT, PROFILE, SKILL,
                                            STARTUP_REFERENCE, STARTUP_HEADER, STARTER)

ROOT = Path(__file__).resolve().parents[1]
P = (MANIFEST, COMPAT, CONTRACT, PROFILE, SKILL, "tests/test_ci_wait.py",
     "autopilot/ci_wait.py", ".github/workflows/autopilot.yml")


class ReleaseCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.base = {p: ("100644", "a" * 40) for p in P}
        self.head = self.base.copy()
        self.contents = {p: (ROOT / p).read_text(encoding="utf-8") for p in P}
        # Legacy fixture keeps the original startup profile so that older
        # compatibility tests continue exercising the exact previous contract.
        archived = (ROOT / STARTUP_REFERENCE).read_text(encoding="utf-8")
        self.assertTrue(archived.startswith(STARTUP_HEADER))
        old_prompt = archived[len(STARTUP_HEADER):-1]
        for path in (MANIFEST, COMPAT):
            def restore(m):
                interface = m["extensions"]["com.openai"]["interface"] if "extensions" in m else m["interface"]
                interface["defaultPrompt"][0] = old_prompt
            self.rewrite(path, restore)
        self.prior = self.contents.copy()

    def audit(self):
        return evaluate(self.base, self.head,
                        lambda rev, path: (self.prior if rev == "base" else self.contents)[path],
                        "base", "head")

    def rewrite(self, path, transform):
        row = json.loads(self.contents[path])
        transform(row)
        self.contents[path] = json.dumps(row)

    def test_current_package_passes_and_new_files_are_allowed(self):
        self.head["autopilot/new.py"] = ("100644", "b" * 40)
        self.assertEqual(self.audit(), [])

    def test_deleted_or_symlinked_regression_tests_are_rejected(self):
        del self.head["tests/test_ci_wait.py"]
        self.head["autopilot/ci_wait.py"] = ("120000", "b" * 40)
        self.assertIn("REMOVED_OR_NONREGULAR:tests/test_ci_wait.py", self.audit())
        self.assertIn("REMOVED_OR_NONREGULAR:autopilot/ci_wait.py", self.audit())

    def test_old_version_rejected_even_when_manifests_match(self):
        for path in (MANIFEST, COMPAT):
            self.rewrite(path, lambda m: m.update(version="0.42.1-1"))
        self.assertIn("PACKAGE_VERSION_DOWNGRADE", self.audit())

    def test_default_prompt_regression_rejected_even_when_manifests_match(self):
        self.rewrite(MANIFEST, lambda m: m["extensions"]["com.openai"]["interface"].update(defaultPrompt=["Old profile"]))
        self.rewrite(COMPAT, lambda m: m["interface"].update(defaultPrompt=["Old profile"]))
        self.assertIn("DEFAULT_PROFILE_REGRESSION", self.audit())

    def test_contract_and_per_commit_report_cannot_disappear(self):
        self.contents[CONTRACT] = "# obsolete"
        self.contents[PROFILE] = "# old profile"
        self.assertIn("CANONICAL_CONTRACT_REGRESSION", self.audit())
        self.assertIn("PER_COMMIT_PROFILE_REGRESSION:" + PROFILE, self.audit())

    def test_manifest_version_mismatch_is_rejected(self):
        self.rewrite(COMPAT, lambda m: m.update(version="0.44.0"))
        self.assertIn("MANIFEST_VERSION_MISMATCH", self.audit())

    def test_numeric_hotfix_versions_are_ordered_without_downgrade(self):
        from autopilot.release_compatibility import _version
        self.assertLess(_version("0.43.3-6"), _version("0.43.3-6.1"))
        self.assertLess(_version("0.43.3-6.2"), _version("0.43.3-6.10"))
        self.assertLess(_version("0.43.3-6.10"), _version("0.43.3-7"))
        self.assertLess(_version("0.43.3-7"), _version("0.43.3"))
        # Pin the synthetic baseline independently of the checked-out release.
        for path in (MANIFEST, COMPAT):
            baseline = json.loads(self.prior[path])
            baseline["version"] = "0.43.3-6"
            self.prior[path] = json.dumps(baseline)
            self.rewrite(path, lambda v: v.update(version="0.43.3-6.1"))
        self.assertEqual(self.audit(), [])
        self.prior = self.contents.copy()
        for path in (MANIFEST, COMPAT):
            self.rewrite(path, lambda v: v.update(version="0.43.3-6"))
        self.assertIn("PACKAGE_VERSION_DOWNGRADE", self.audit())
        for bad in ("0.43.3-6.01", "0.43.3-6.", "0.43.3-06.1",
                    "0.43.3-6.rc", "0.43.3-6.1+build", "0.43.3-6.١"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                _version(bad)


    def test_reentry_contract_cannot_disappear_or_move_out_of_canonical_contract(self):
        for marker in ("COMMAND-REENTRY-V1","--repeat-until-deadline"):
            with self.subTest(marker=marker):
                self.contents=self.prior.copy()
                self.assertIn(marker,self.prior[CONTRACT])
                self.contents[CONTRACT]=self.contents[CONTRACT].replace(marker,"REMOVED")
                self.contents[SKILL]+="\\n"+marker
                self.assertIn("COMMAND_REENTRY_REGRESSION",self.audit())

    def test_pre_reentry_baseline_can_still_be_audited(self):
        # The gate protects features present in the reviewed base, not an
        # invented requirement retroactively imposed on older releases.
        for marker in ("COMMAND-REENTRY-V1","--repeat-until-deadline"):
            self.prior[CONTRACT]=self.prior[CONTRACT].replace(marker,"LEGACY")
            self.contents[CONTRACT]=self.contents[CONTRACT].replace(marker,"LEGACY")
        self.assertEqual(self.audit(),[])

    def test_current_profile_cannot_regress_to_legacy_defaults(self):
        for path in (MANIFEST, COMPAT):
            def downgrade(m):
                interface = m["extensions"]["com.openai"]["interface"] if "extensions" in m else m["interface"]
                interface["defaultPrompt"][0] = interface["defaultPrompt"][0].replace("480 sekund", "180 sekund")
            self.rewrite(path, downgrade)
        self.assertIn("CURRENT_PROFILE_REGRESSION", self.audit())

    def test_single_version_contract_cannot_disappear(self):
        self.contents[CONTRACT]=self.contents[CONTRACT].replace("SINGLE-VERSION-V1","REMOVED")
        self.assertIn("SINGLE_VERSION_CONTRACT_REGRESSION",self.audit())

    def migrate_startup_metadata(self):
        old = json.loads(self.prior[MANIFEST])["extensions"]["com.openai"]["interface"]["defaultPrompt"][0]
        self.head[STARTUP_REFERENCE] = ("100644", "b" * 40)
        self.contents[STARTUP_REFERENCE] = STARTUP_HEADER + old + "\n"
        self.contents[SKILL] += "\nRead references/manifest-startup-profile.md\n"
        for path in (MANIFEST, COMPAT):
            def migrate(m):
                interface = m["extensions"]["com.openai"]["interface"] if "extensions" in m else m["interface"]
                interface.update(defaultPrompt=[STARTER], longDescription="Short description.")
            self.rewrite(path, migrate)

    def test_short_metadata_preserves_exact_original_profile(self):
        self.migrate_startup_metadata()
        self.assertEqual(self.audit(), [])

    def test_migration_rejects_lost_profile_and_invalid_metadata(self):
        self.migrate_startup_metadata()
        self.contents[STARTUP_REFERENCE] += "changed"
        self.assertIn("STARTUP_PROFILE_CONTENT_CHANGED", self.audit())
        for path in (MANIFEST, COMPAT):
            def invalid(m):
                interface = m["extensions"]["com.openai"]["interface"] if "extensions" in m else m["interface"]
                interface["defaultPrompt"].append("x" * 129)
            self.rewrite(path, invalid)
        self.assertIn("INVALID_STARTUP_METADATA", self.audit())

    def test_migration_requires_regular_referenced_profile(self):
        self.migrate_startup_metadata()
        del self.head[STARTUP_REFERENCE]
        self.assertIn("MISSING_STARTUP_PROFILE", self.audit())

    def test_migrated_base_cannot_restore_oversized_manifest(self):
        legacy = self.prior.copy()
        self.migrate_startup_metadata()
        self.base = self.head.copy()
        self.prior = self.contents.copy()
        self.assertEqual(self.audit(), [])
        for path in (MANIFEST, COMPAT):
            self.contents[path] = legacy[path]
        self.assertIn("STARTUP_METADATA_REGRESSION", self.audit())

    def test_malformed_base_starters_are_reported_without_exception(self):
        original = self.prior[MANIFEST]
        for invalid in ([], "", "legacy", [None], [" "], ["legacy", 3]):
            with self.subTest(invalid=invalid):
                base = json.loads(original)
                base["extensions"]["com.openai"]["interface"]["defaultPrompt"] = invalid
                self.prior[MANIFEST] = json.dumps(base)
                self.assertIn("INVALID_BASE_STARTUP_METADATA", self.audit())

    def test_unicode_line_separators_are_rejected_in_compact_starters(self):
        self.migrate_startup_metadata()
        self.assertEqual(self.audit(), [])
        original = self.contents.copy()
        for separator in ("\u0085", "\u2028", "\u2029"):
            with self.subTest(separator=repr(separator)):
                self.contents = original.copy()
                for path in (MANIFEST, COMPAT):
                    def invalid(m):
                        interface = m["extensions"]["com.openai"]["interface"] if "extensions" in m else m["interface"]
                        interface["defaultPrompt"].append("Start" + separator + "Continue")
                    self.rewrite(path, invalid)
                self.assertIn("INVALID_STARTUP_METADATA", self.audit())

    def test_compact_manifest_boolean_and_number_are_not_equivalent(self):
        self.migrate_startup_metadata()
        self.assertEqual(self.audit(), [])
        original = self.contents.copy()
        for left, right in ((True, 1), (False, 0), (1, True), (0, False)):
            with self.subTest(left=left, right=right):
                self.contents = original.copy()
                self.rewrite(MANIFEST, lambda m: m["extensions"]["com.openai"]["interface"].update(
                    {"fixtureType": left}))
                self.rewrite(COMPAT, lambda m: m["interface"].update({"fixtureType": right}))
                self.assertIn("INVALID_STARTUP_METADATA", self.audit())

    def test_nonfinite_numbers_are_rejected_in_both_manifest_shapes(self):
        self.migrate_startup_metadata()
        for path in (MANIFEST, COMPAT):
            self.rewrite(path, lambda m: m.update(fixtureNumber={"nested": ["NUMBER_SENTINEL"]}))
        original = self.contents.copy()
        for value in ("NaN", "Infinity", "-Infinity", "1e309", "-1e309"):
            with self.subTest(value=value):
                self.contents = {k: v.replace('"NUMBER_SENTINEL"', value)
                                 for k, v in original.items()}
                self.assertIn("INVALID_RELEASE_METADATA:ValueError", self.audit())
        self.contents = {k: v.replace('"NUMBER_SENTINEL"', "-1.25e2")
                         for k, v in original.items()}
        self.assertEqual(self.audit(), [])

    def test_checked_out_compact_package_preserves_release(self):
        paths = P + (STARTUP_REFERENCE,)
        actual = {p: (ROOT / p).read_text(encoding="utf-8") for p in paths}
        tree = {p: ("100644", "a" * 40) for p in paths}
        self.assertEqual(evaluate(tree, tree, lambda rev, path: actual[path], "base", "head"), [])
