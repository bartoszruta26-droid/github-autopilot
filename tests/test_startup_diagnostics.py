"""Regression tests for independent, evidence-only startup diagnostics."""
import unittest
from autopilot.startup_diagnostics import startup_receipt


class StartupDiagnosticsTests(unittest.TestCase):
    def test_package_read_does_not_prove_native_activation(self):
        r = startup_receipt(catalog=True, native_read="failed",
                            package_version="0.43.3-6.27", github_read="ok")
        self.assertEqual(r["nativeRead"], "failed")
        self.assertEqual(r["packageVersion"], "0.43.3-6.27")
        self.assertEqual(r["githubRead"], "ok")
        self.assertFalse(r["nativeActivationVerified"])
        self.assertFalse(r["executionVerified"])

    def test_catalog_alone_does_not_prove_native_or_github_access(self):
        r = startup_receipt(catalog=True)
        self.assertEqual(r["nativeRead"], "unknown")
        self.assertEqual(r["githubRead"], "unknown")
        self.assertFalse(r["nativeActivationVerified"])

    def test_native_success_requires_observed_version(self):
        with self.assertRaises(ValueError):
            startup_receipt(catalog=True, native_read="ok")
        r = startup_receipt(catalog=True, native_read="ok", native_version="1.2.3")
        self.assertTrue(r["nativeReadVerified"])
        self.assertFalse(r["nativeActivationVerified"])
        self.assertFalse(r["executionVerified"])

    def test_cli_is_independent_of_skill_files(self):
        import json
        import subprocess
        import sys
        result = subprocess.run([sys.executable, "-m", "autopilot.startup_diagnostics",
                                 "--catalog", "yes", "--native-read", "failed",
                                 "--package-version", "0.43.3-6.27", "--github-read", "ok"],
                                check=True, capture_output=True, text=True)
        receipt = json.loads(result.stdout)
        self.assertFalse(receipt["nativeReadVerified"])
        self.assertEqual(receipt["githubRead"], "ok")

    def test_native_read_without_version_preserves_uncertainty(self):
        r = startup_receipt(catalog=True, native_read="ok_unversioned",
                            package_version="0.43.3-6.27", github_read="ok")
        self.assertTrue(r["nativeReadVerified"])
        self.assertIsNone(r["nativeVersion"])
        self.assertEqual(r["versionComparison"], "unknown")
        self.assertFalse(r["nativeActivationVerified"])
        self.assertFalse(r["executionVerified"])

    def test_unversioned_status_is_native_only(self):
        with self.assertRaises(ValueError):
            startup_receipt(native_read="ok_unversioned", native_version="1.2.3")
        with self.assertRaises(ValueError):
            startup_receipt(github_read="ok_unversioned")

    def test_cli_accepts_unversioned_native_read(self):
        import json
        import subprocess
        import sys
        result = subprocess.run([sys.executable, "-m", "autopilot.startup_diagnostics",
                                 "--native-read", "ok_unversioned", "--package-version", "1.2.3"],
                                check=True, capture_output=True, text=True)
        receipt = json.loads(result.stdout)
        self.assertTrue(receipt["nativeReadVerified"])
        self.assertIsNone(receipt["nativeVersion"])

    def test_metadata_version_does_not_imply_package_file_read(self):
        r = startup_receipt(package_version="1.2.3")
        self.assertEqual(r["packageRead"], "unknown")
        self.assertFalse(r["packageReadVerified"])

    def test_failed_package_file_read_preserves_known_metadata(self):
        r = startup_receipt(package_version="1.2.3", package_read="failed")
        self.assertEqual(r["packageVersion"], "1.2.3")
        self.assertEqual(r["packageRead"], "failed")
        self.assertFalse(r["packageReadVerified"])

    def test_successful_package_read_is_not_native_activation(self):
        r = startup_receipt(package_read="ok", native_read="failed")
        self.assertTrue(r["packageReadVerified"])
        self.assertFalse(r["nativeReadVerified"])
        self.assertFalse(r["nativeActivationVerified"])
        self.assertFalse(r["executionVerified"])

    def test_invalid_package_read_status_rejected(self):
        for value in (True, None, "ok_unversioned"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                startup_receipt(package_read=value)

    def test_cli_separates_metadata_and_package_file_read(self):
        import json
        import subprocess
        import sys
        result = subprocess.run([sys.executable, "-m", "autopilot.startup_diagnostics",
                                 "--package-version", "1.2.3", "--package-read", "failed"],
                                check=True, capture_output=True, text=True)
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt["packageVersion"], "1.2.3")
        self.assertEqual(receipt["packageRead"], "failed")

    def test_differing_versions_are_preserved(self):
        r = startup_receipt(catalog=True, native_read="ok",
                            native_version="0.43.3-6.24",
                            package_version="0.43.3-6.27")
        self.assertEqual(r["versionComparison"], "mismatch")
        self.assertEqual(r["nativeVersion"], "0.43.3-6.24")

    def test_reject_contradictory_or_invalid_observations(self):
        for kw in (dict(catalog="true"), dict(native_read="failed", native_version="1.2.3"),
                   dict(github_read="installed"), dict(package_version="latest")):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                startup_receipt(**kw)


if __name__ == "__main__":
    unittest.main()
