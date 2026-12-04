"""Local integration evidence, not execution on a scheduled ChatGPT host."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from autopilot.code_repair import plan_code_repair
from autopilot.operation_guard import preflight, verify_write
from autopilot.scheduled_start import scheduled_start_plan, scheduled_run_decision


class ScheduledRepairFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        PYTHONDONTWRITEBYTECODE="1")
        self.git("init", "--quiet")
        self.git("config", "--local", "user.name", "Synthetic integration fixture")
        self.git("config", "--local", "user.email", "fixture@example.invalid")
        self.git("config", "--local", "commit.gpgsign", "false")
        self.source = "src/counter.py"
        self.test = "tests/test_counter.py"
        (self.root / "src").mkdir()
        (self.root / "tests").mkdir()
        self.bad = "def increment_once(value):\n    value += 1\n    value += 1\n    return value\n"
        self.good = "def increment_once(value):\n    value += 1\n    return value\n"
        (self.root / self.source).write_text(self.bad, encoding="utf-8")
        (self.root / self.test).write_text(
            "import unittest\nfrom src.counter import increment_once\n"
            "class CounterTests(unittest.TestCase):\n"
            "    def test_once(self):\n        self.assertEqual(increment_once(0), 1)\n",
            encoding="utf-8")
        self.git("add", "--", self.source, self.test)
        self.git("commit", "-qm", "Synthetic baseline")
        self.head = self.git("rev-parse", "HEAD")
        self.repo = "fixture/local-repair"
        self.startup = scheduled_start_plan(
            github_available=True, repo_access=True, direct_first=True,
            direct_authorized=True, direct_scope_complete=True, target_read=True)

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), *args], env=self.env, check=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            timeout=15).stdout.strip()

    def regression(self):
        return subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests",
             "-p", "test_counter.py"], cwd=self.root, env=self.env,
            capture_output=True, text=True, timeout=15)

    def receipt(self, path):
        data = subprocess.run(
            ["git", "-C", str(self.root), "show", self.head + ":" + path],
            env=self.env, check=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=15).stdout
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        self.assertEqual(blob, self.git("rev-parse", self.head + ":" + path))
        return {"repository": self.repo, "commitSha": self.head,
                "path": path, "blobSha": blob}

    def dispatch(self, **kw):
        return plan_code_repair(**{
            "repository": self.repo, "task_id": "FIXTURE-079",
            "target_sha": self.head, "observed_head": self.git("rev-parse", "HEAD"),
            "scope_authorized": True, "write_authorized": True,
            "source_paths": (self.source,), "test_paths": (self.test,),
            "allowed_read_paths": ("src", "tests"),
            "allowed_write_paths": (self.source,),
            "planned_changed_paths": (self.source,), **kw})

    def gate(self, **kw):
        return scheduled_run_decision(self.startup, **{
            "target_read": True, "stage": "standard", "write_authorized": True,
            "read_only": False, "within_budget": True, **kw})

    def test_metadata_to_real_red_green_commit_and_next_task(self):
        first = self.gate()
        self.assertFalse(first["reportAllowed"])
        self.assertEqual(first["nextAction"], "READ_TARGET_FILE")
        self.assertEqual(self.dispatch()["path"], self.source)
        sr = self.receipt(self.source)
        self.assertEqual(self.dispatch(read_receipts=[sr])["nextAction"], "ASSESS_FINDING")
        known = dict(finding="PRESENT", finding_evidence="Two increments in actual fixture source")
        self.assertEqual(self.dispatch(read_receipts=[sr], **known)["path"], self.test)
        tr = self.receipt(self.test)
        red = self.regression()
        self.assertNotEqual(red.returncode, 0)
        self.assertIn("AssertionError: 2 != 1", red.stderr)
        self.assertEqual(self.dispatch(read_receipts=[sr, tr], **known,
            test_plan_evidence="Observed failing counter test")["nextAction"], "PREPARE_PATCH")
        (self.root / self.source).write_text(self.good, encoding="utf-8")
        self.assertEqual(self.gate(stage="content")["nextAction"], "CHECK_CONTENT")
        self.assertEqual(self.git("diff", "--name-only"), self.source)
        green = self.regression()
        self.assertEqual(green.returncode, 0, green.stderr)
        self.assertEqual(self.gate(stage="checked")["nextAction"], "ATTEMPT_WRITE")
        guard = self.write_guard(self.git("diff", "--name-only").splitlines())
        self.assertTrue(guard["ready"], guard)

        self.git("add", "--", self.source)
        self.git("commit", "-qm", "Repair synthetic duplicate increment")
        self.assertEqual(self.gate(stage="write_attempted")["nextAction"], "RECONCILE_WRITE")
        self.assertNotEqual(self.git("rev-parse", "HEAD"), self.head)
        self.assertEqual(self.git("show", "HEAD:" + self.source), self.good.strip())
        self.assertEqual(self.git("status", "--porcelain"), "")
        committed = self.git("rev-parse", "HEAD")
        evidence = verify_write(commit_sha=committed, observed_commit=self.git("rev-parse", "HEAD"),
            content_match=self.git("show", "HEAD:" + self.source) == self.good.strip(),
            diff_in_scope=self.git("diff-tree", "--no-commit-id", "--name-only", "-r", committed) == self.source,
            tests_required=True, ci_head=committed, ci_status=None)
        self.assertFalse(evidence["verified"])
        self.assertIn("CI_NOT_VERIFIED", evidence["reasons"])
        # The fixture has actual local regression evidence, not a GitHub CI receipt.
        # The following classifier call is a simulated verified-host observation.
        result = self.gate(stage="verified", verified_units=1)
        self.assertFalse(result["reportAllowed"])
        self.assertEqual(result["nextAction"], "READ_TARGET_FILE")

    def test_stale_source_cannot_prepare_patch_after_another_commit(self):
        sr, tr = self.receipt(self.source), self.receipt(self.test)
        self.git("commit", "--allow-empty", "-qm", "Concurrent fixture revision")
        self.assertEqual(self.dispatch(read_receipts=[sr, tr], finding="PRESENT",
            finding_evidence="Previously observed", test_plan_evidence="Previously planned")[
                "nextAction"], "RECONCILE_TARGET")

    def test_uncertain_commit_is_not_replayed_when_independent_work_exists(self):
        (self.root / self.source).write_text(self.good, encoding="utf-8")
        self.git("add", "--", self.source)
        self.git("commit", "-qm", "Observed remote effect simulation")
        count = self.git("rev-list", "--count", "HEAD")
        decision = self.gate(stage="write_attempted", dependent_blocked=True,
            blocker_evidence="Synthetic lost response", independent_tasks_available=True,
            reconciliation_access=True)
        self.assertEqual(decision["nextAction"], "RECONCILE_WRITE")
        self.assertTrue(decision["pendingWrite"])
        self.assertFalse(decision["reportAllowed"])
        self.assertEqual(self.dispatch(pending_write=True)["nextAction"], "RECONCILE_WRITE")
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), count)


    def write_guard(self, changed):
        return preflight(repository=self.repo, branch=self.git("branch", "--show-current"),
                         planned_head=self.head, observed_head=self.git("rev-parse", "HEAD"),
                         authorized=True, mode="EDIT", allowed_paths=(self.source,),
                         changed_paths=changed, rules_reviewed=True)

    def test_actual_diff_outside_scope_blocks_write(self):
        (self.root / self.source).write_text(self.good, encoding="utf-8")
        with (self.root / self.test).open("a", encoding="utf-8") as handle:
            handle.write("# Unapproved extra change\n")
        result = self.write_guard(self.git("diff", "--name-only").splitlines())
        self.assertFalse(result["ready"])
        self.assertIn("OUTSIDE_SCOPE", result["reasons"])
        self.assertEqual(self.git("rev-parse", "HEAD"), self.head)

    def test_head_changed_after_patch_preparation_blocks_write(self):
        self.git("commit", "--allow-empty", "-qm", "Concurrent revision")
        (self.root / self.source).write_text(self.good, encoding="utf-8")
        result = self.write_guard(self.git("diff", "--name-only").splitlines())
        self.assertFalse(result["ready"])
        self.assertIn("HEAD_UNCONFIRMED_OR_CHANGED", result["reasons"])
