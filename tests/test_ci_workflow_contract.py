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
                      "test_evidence_ledger.py", "test_discovery.py", "test_work_orchestration.py",
                      "test_work_store.py", "test_work_evidence.py", "test_work_transport.py", "test_work_watchdog.py",
                      "test_local_coordinator.py",
                      "test_multi_repo.py", "test_time_budget.py", "test_portfolio_budget.py",
                      "test_benchmark.py", "test_performance_trace.py", "test_performance_gate.py",
                      "test_performance_evidence.py", "test_performance_benchmark.py",
                      "test_immutable_cache.py", "test_read_batch.py", "test_context_bundle.py",
                      "test_incremental_analysis.py", "test_test_selection.py", "test_parallel_wave.py",
                      "test_run_reporting.py", "test_android_benchmark.py", "test_course_progress.py", "test_artifact_transfer.py", "test_artifact_stream.py", "test_runner.py", "test_github_release.py", "test_github_release_workflow.py", "test_ci_workflow_contract.py",
                      "test_scheduled_start.py", "test_scheduled_run_decision.py",
                      "test_schedule_prompt.py", "test_code_repair.py", "test_skill_audit.py",
                      "test_skill_generator.py", "test_modular_skills.py",
                      "test_mobywatel_qwen_profile.py", "test_mobywatel_qwen_encoding.py"):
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
        for name, minutes in (("Install audio test dependencies (ephemeral CI runner)",14),
                              ("Install isolated BWE fixture dependencies",4),
                              ("Install audio conversion test dependency",14)):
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

    def test_runner_and_preinstalled_audio_checks(self):
        self.assertEqual(self.workflow.count("runs-on: ubuntu-24.04"), 2)
        for name in ("Install audio test dependencies (ephemeral CI runner)",
                     "Install audio conversion test dependency"):
            step = self.step(name)
            with self.subTest(name=name):
                self.assertIn("set -euo pipefail", step)
                self.assertIn("if ! (command -v", step)
                self.assertIn("command -v ffmpeg", step)
                self.assertIn("command -v ffprobe", step)
                self.assertIn("grep soxr", step)
                self.assertIn("          fi", step.splitlines())
        self.assertIn("command -v espeak", self.step("Install audio test dependencies (ephemeral CI runner)"))

    def test_pip_retries_bounded_without_unpinning_fixture(self):
        step=self.step("Install isolated BWE fixture dependencies")
        self.assertIn("--timeout 30 --retries 2",step)
        for package in ("numpy==2.2.6","onnx==1.18.0","onnxruntime==1.22.1"):
            self.assertIn(package,step)
        self.assertIn("--only-binary=:all:",step)


class ExactCheckoutContractTests(unittest.TestCase):
    def setUp(self):
        self.workflow=WORKFLOW.read_text(encoding="utf-8")
        self.jobs=self.workflow.split("\n  bwe-cpu:",1)

    def test_both_jobs_pin_event_source_sha(self):
        expected="ref: ${{ github.event.pull_request.head.sha || github.sha }}"
        for section in self.jobs:
            self.assertIn(expected,section)
            self.assertIn("persist-credentials: false",section)
        self.assertIn("contents: read",self.workflow)
        self.assertNotIn("pull_request_target:",self.workflow)

    def test_both_jobs_verify_checkout_before_tests_or_dependencies(self):
        for section, next_step in zip(self.jobs,("Core preflight","Install isolated BWE fixture dependencies")):
            name="- name: Verify exact candidate checkout"
            self.assertIn(name,section)
            start=section.index(name)
            end=section.index("- name: "+next_step,start)
            step=section[start:end]
            self.assertIn("EXPECTED_SOURCE_SHA: ${{ github.event.pull_request.head.sha || github.sha }}",step)
            self.assertIn('actual_sha="$(git rev-parse HEAD)"',step)
            self.assertIn('test "$actual_sha" = "$EXPECTED_SOURCE_SHA"',step)
            self.assertIn("git rev-parse 'HEAD^{tree}'",step)
            self.assertIn("git status --porcelain --untracked-files=all",step)
            self.assertIn("source-provenance.json",step)
            self.assertIn("GITHUB_RUN_ID",step)
            self.assertIn("GITHUB_RUN_ATTEMPT",step)
            self.assertIn("GITHUB_JOB",step)

    def test_public_draft_receipt_retained_alongside_private(self):
        verify=self.jobs[0]
        self.assertIn("> .autopilot-state/public-draft.json",verify)
        self.assertIn("cat .autopilot-state/public-draft.json",verify)
        self.assertIn("> .autopilot-state/private-package.json",verify)
        self.assertIn("path: .autopilot-state/",verify)

    def test_evidence_upload_keeps_partial_reports_and_rejects_empty_artifacts(self):
        verify = self.jobs[0]
        upload, separator, after = verify.partition("      - name: Upload evidence\n")
        self.assertTrue(separator)
        self.assertLess(upload.index("source-provenance.json"),
                        upload.index("- name: Install audio test dependencies"))
        block = after.split("\n      - name:", 1)[0]
        for marker in ("if: always()", "uses: actions/upload-artifact@v4",
                       "path: .autopilot-state/", "include-hidden-files: true",
                       "if-no-files-found: error"):
            with self.subTest(marker=marker):
                self.assertIn(marker, block)


class AudioDependencyResilienceTests(unittest.TestCase):
    def setUp(self):
        self.workflow = WORKFLOW.read_text(encoding="utf-8")
        self.verify, self.bwe = self.workflow.split("\n  bwe-cpu:", 1)

    def test_job_budgets_leave_room_for_tests_after_installs(self):
        self.assertIn("    timeout-minutes: 32\n", self.verify)
        self.assertIn("    timeout-minutes: 26\n", self.bwe)
        self.assertNotIn("continue-on-error", self.workflow)

    def test_both_jobs_exercise_soxr_not_just_help_output(self):
        for section in (self.verify, self.bwe):
            with self.subTest(section=section[:40]):
                self.assertIn("ffmpeg -version", section)
                self.assertIn("ffprobe -version", section)
                self.assertIn("anullsrc=r=44100:cl=mono", section)
                self.assertIn("aresample=96000:resampler=soxr", section)
                self.assertIn("-f null -", section)

    def test_both_install_steps_record_elapsed_observation(self):
        self.assertEqual(self.workflow.count("install_started=$SECONDS"), 2)
        self.assertEqual(self.workflow.count("SECONDS-install_started"), 2)

class CoordinatorPreflightContractTests(unittest.TestCase):
    def test_compile_is_required_before_core_preflight(self):
        verify = WORKFLOW.read_text(encoding="utf-8").split("\n  bwe-cpu:", 1)[0]
        start = verify.index("- name: Compile Python sources and tests")
        end = verify.index("- name: Core preflight")
        self.assertLess(start, end)
        self.assertIn("run: python -m compileall -q autopilot tests publication",
                      verify[start:end])
        self.assertNotIn("continue-on-error", verify[start:end])

class MeasuredPerformanceContractTests(unittest.TestCase):
    def test_synthetic_benchmark_is_required_and_retains_exact_checkout_report(self):
        verify=WORKFLOW.read_text(encoding="utf-8").split("\n  bwe-cpu:",1)[0]
        start=verify.index("- name: Measure synthetic immutable read planner")
        end=verify.index("- name: Install audio test dependencies")
        self.assertLess(start,end)
        segment=verify[start:end]
        self.assertIn('--source-sha "$(git rev-parse HEAD)"',segment)
        self.assertIn(".autopilot-state/performance-benchmark.json",segment)
        self.assertIn('d["observation"]=="SYNTHETIC"',segment)
        self.assertIn('len(d["validationComparisons"])==5',segment)
        self.assertNotIn("continue-on-error",segment)

    def test_synthetic_benchmark_provenance_is_bound_before_audio_install(self):
        verify=WORKFLOW.read_text(encoding="utf-8").split("\n  bwe-cpu:",1)[0]
        start=verify.index("- name: Measure synthetic immutable read planner")
        check=verify.index("- name: Verify synthetic benchmark provenance")
        end=verify.index("- name: Install audio test dependencies")
        self.assertLess(start,check)
        self.assertLess(check,end)
        for step in (verify[start:check],verify[check:end]):
            self.assertIn('test "$(git rev-parse HEAD)" = "$EXPECTED_SOURCE_SHA"',step)
            self.assertIn("timeout-minutes: 2",step)
            self.assertNotIn("continue-on-error",step)
        for marker in ("validate_ci_report(", "source-provenance.json",
                       "HEAD^{tree}", "GITHUB_RUN_ID","GITHUB_RUN_ATTEMPT",
                       "GITHUB_JOB","repeats=7"):
            self.assertIn(marker,verify[check:end])


class GoNativeWorkflowIntegrityTests(unittest.TestCase):
    def test_exact_fuzz_command_and_single_workflow_body(self):
        workflow=(WORKFLOW.parent/"native-go-compare.yml").read_text(encoding="utf-8")
        command="go test -run='^$' -fuzz='^FuzzCanonicalize$' -fuzztime=15s -parallel=2 ./native/identity/go | tee .go-evidence/fuzz.txt"
        self.assertEqual(workflow.count(command),1)
        for marker in ("go build -trimpath -o /tmp/apnc-go",
                       "- name: Compare exact outputs and complete call times",
                       "- uses: actions/upload-artifact@v4"):
            self.assertEqual(workflow.count(marker),1)
        self.assertNotIn("continue-on-error",workflow)
        self.assertIn("set -euo pipefail",workflow)
