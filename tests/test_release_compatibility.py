"""Regression checks for the released profile preservation gate."""
import json
import unittest
from pathlib import Path
from autopilot.release_compatibility import (evaluate, MANIFEST, COMPAT, CONTRACT, PROFILE, SKILL)

ROOT = Path(__file__).resolve().parents[1]
P = (MANIFEST, COMPAT, CONTRACT, PROFILE, SKILL, "tests/test_ci_wait.py",
     "autopilot/ci_wait.py", ".github/workflows/autopilot.yml")


class ReleaseCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.base = {p: ("100644", "a" * 40) for p in P}
        self.head = self.base.copy()
        self.contents = {p: (ROOT / p).read_text(encoding="utf-8") for p in P}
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
        for path in (MANIFEST, COMPAT):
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


    def test_codex_shape_must_not_replace_agent_plugin_manifest(self):
        def replace_shape(row):
            row["interface"] = row.pop("extensions")["com.openai"]["interface"]
        self.rewrite(MANIFEST, replace_shape)
        self.assertIn("MANIFEST_INTERFACE_LAYOUT:" + MANIFEST, self.audit())

    def test_agent_plugin_shape_must_not_replace_codex_manifest(self):
        def replace_shape(row):
            row["extensions"] = {"com.openai": {"interface": row.pop("interface")}}
        self.rewrite(COMPAT, replace_shape)
        self.assertIn("MANIFEST_INTERFACE_LAYOUT:" + COMPAT, self.audit())
