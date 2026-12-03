"""Core CI evidence must be available before slow audio dependencies."""
from pathlib import Path
import unittest

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/autopilot.yml"


class CIWorkflowContractTests(unittest.TestCase):
    def setUp(self):
        self.workflow = WORKFLOW.read_text(encoding="utf-8")
        self.verify, self.bwe = self.workflow.split("\n  bwe-cpu:", 1)

    def test_core_preflight_precedes_audio_install(self):
        self.assertIn("- name: Core preflight (no audio dependencies)", self.verify)
        self.assertLess(self.verify.index("- name: Core preflight"),
                        self.verify.index("- name: Install audio test dependencies"))

    def test_core_preflight_checks_real_regression_suites(self):
        start = self.verify.index("- name: Core preflight") if "- name: Core preflight" in self.verify else -1
        self.assertGreaterEqual(start, 0)
        end = self.verify.index("- name: Install audio test dependencies")
        step = self.verify[start:end]
        for suite in ("test_schema_identity.py", "test_package_source_integrity.py",
                      "test_public_listing_integrity.py", "test_ci_release_consistency.py",
                      "test_plugin_package.py", "test_private_package.py", "test_public_draft.py",
                      "test_ci_diagnostics.py", "test_release_gates.py", "test_adaptation.py",
                      "test_evidence_ledger.py", "test_ci_workflow_contract.py"):
            with self.subTest(suite=suite):
                self.assertIn(suite, step)
        self.assertIn("python -m unittest discover -s tests -p", step)
        self.assertIn("set -euo pipefail", step)
        self.assertNotIn("continue-on-error", step)

    def test_full_ci_and_bwe_are_still_required_evidence(self):
        order = ("- name: Install audio test dependencies", "- name: Unit tests",
                 "- name: Run legacy dry-run smoke test", "- name: Build exact private package",
                 "- name: Build separate public draft")
        positions = [self.verify.index(name) for name in order]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("run: python -m unittest discover -s tests -v", self.verify)
        self.assertIn("Test BWE with actual CPU inference on synthetic graph", self.bwe)
        self.assertNotIn("continue-on-error", self.workflow)


class DependencyInstallBudgetTests(unittest.TestCase):
    def setUp(self):
        self.workflow=WORKFLOW.read_text(encoding="utf-8")

    def step(self, name):
        start=self.workflow.index("      - name: "+name+"\n")
        end=self.workflow.find("\n      - name:",start+1)
        return self.workflow[start:] if end==-1 else self.workflow[start:end]

    def test_dependency_steps_have_bounded_execution(self):
        for name, minutes in (("Install audio test dependencies (ephemeral CI runner)",6),
                              ("Install isolated BWE fixture dependencies",4),
                              ("Install audio conversion test dependency",4)):
            with self.subTest(name=name):
                self.assertIn(f"        timeout-minutes: {minutes}\n",self.step(name))

    def test_apt_network_retries_and_timeouts_are_bounded(self):
        for name in ("Install audio test dependencies (ephemeral CI runner)",
                     "Install audio conversion test dependency"):
            with self.subTest(name=name):
                commands=[line for line in self.step(name).splitlines() if "sudo apt-get" in line]
                self.assertEqual(len(commands),2)
                for command in commands:
                    self.assertIn("Acquire::Retries=2",command)
                    self.assertIn("Acquire::http::Timeout=30",command)
                    self.assertIn("Acquire::https::Timeout=30",command)

    def test_pip_retries_bounded_without_unpinning_fixture(self):
        step=self.step("Install isolated BWE fixture dependencies")
        self.assertIn("--timeout 30 --retries 2",step)
        for package in ("numpy==2.2.6","onnx==1.18.0","onnxruntime==1.22.1"):
            self.assertIn(package,step)
        self.assertIn("--only-binary=:all:",step)
