"""Regression: metadata alone must lead to actual code, not a final report."""
import unittest
from autopilot.code_repair import plan_code_repair

SHA, OTHER, BLOB = "a" * 40, "b" * 40, "c" * 40
REPO = "owner/project"
SOURCE, TEST = "src/Timer.cpp", "tests/timer_regression.cpp"


def receipt(path, **kw):
    return {"repository": REPO, "commitSha": SHA, "path": path, "blobSha": BLOB, **kw}


class CodeRepairTests(unittest.TestCase):
    def plan(self, **kw):
        return plan_code_repair(**{
            "repository": REPO, "task_id": "FIX-079", "target_sha": SHA,
            "observed_head": SHA, "scope_authorized": True, "write_authorized": True,
            "source_paths": (SOURCE,), "test_paths": (TEST,), **kw})

    def test_metadata_only_leads_to_exact_source(self):
        result = self.plan()
        self.assertEqual(result["nextAction"], "READ_TARGET_SOURCE")
        self.assertEqual(result["path"], SOURCE)

    def test_unknown_path_requires_location_not_report(self):
        self.assertEqual(self.plan(source_paths=())["nextAction"], "LOCATE_SOURCE")

    def test_source_is_required_before_claiming_finding(self):
        result = self.plan(finding="PRESENT", finding_evidence="Two calls in timer")
        self.assertEqual(result["nextAction"], "READ_TARGET_SOURCE")

    def test_source_read_requires_assessment(self):
        self.assertEqual(self.plan(read_receipts=[receipt(SOURCE)])["nextAction"],
                         "ASSESS_FINDING")

    def test_confirmed_finding_leads_to_regression_read(self):
        result = self.plan(read_receipts=[receipt(SOURCE)], finding="PRESENT",
                           finding_evidence="Two independent save calls")
        self.assertEqual(result["nextAction"], "READ_REGRESSION_TEST")
        self.assertEqual(result["path"], TEST)

    def test_missing_existing_test_requires_regression_design(self):
        result = self.plan(test_paths=(), read_receipts=[receipt(SOURCE)],
                           finding="PRESENT", finding_evidence="Reproduced from source")
        self.assertEqual(result["nextAction"], "LOCATE_OR_DESIGN_REGRESSION")

    def test_patch_requires_exact_source_and_regression_plan(self):
        args = dict(read_receipts=[receipt(SOURCE), receipt(TEST)],
                    finding="PRESENT", finding_evidence="Source and current behavior")
        self.assertEqual(self.plan(**args)["nextAction"], "PLAN_REGRESSION")
        self.assertEqual(self.plan(**args, test_plan_evidence="One save per tick")[
            "nextAction"], "PREPARE_PATCH")

    def test_existing_fix_is_verified_not_rewritten(self):
        result = self.plan(read_receipts=[receipt(SOURCE)], finding="RESOLVED",
                           finding_evidence="Existing fix on pinned branch")
        self.assertEqual(result["nextAction"], "VERIFY_EXISTING_FIX")

    def test_changed_head_or_old_receipt_requires_reconciliation(self):
        self.assertEqual(self.plan(observed_head=OTHER)["nextAction"], "RECONCILE_TARGET")
        self.assertEqual(self.plan(read_receipts=[receipt(SOURCE, commitSha=OTHER)])[
            "nextAction"], "RECONCILE_TARGET")
        self.assertEqual(self.plan(observed_head=None)["nextAction"], "OBSERVE_HEAD")

    def test_unknown_write_is_reconciled_before_new_work(self):
        result = self.plan(pending_write=True, observed_head=OTHER)
        self.assertEqual(result["nextAction"], "RECONCILE_WRITE")
        self.assertTrue(result["pendingWrite"])

    def test_scope_and_write_authorization(self):
        self.assertEqual(self.plan(scope_authorized=False)["nextAction"], "BLOCKED_SCOPE")
        result = self.plan(write_authorized=False, read_receipts=[receipt(SOURCE)],
                           finding="PRESENT", finding_evidence="Observed")
        self.assertEqual(result["nextAction"], "BLOCKED_WRITE_AUTHORIZATION")

    def test_reject_foreign_duplicate_or_metadata_receipt(self):
        for receipts in ([receipt(SOURCE, repository="other/project")],
                         [receipt(SOURCE), receipt(SOURCE)],
                         [{"path": SOURCE}], [receipt(SOURCE, blobSha="main")]):
            with self.subTest(receipts=receipts), self.assertRaises(ValueError):
                self.plan(read_receipts=receipts)

    def test_reject_invalid_paths_and_unsubstantiated_status(self):
        for kwargs in ({"source_paths": ("../escape",)}, {"finding": "PRESENT"},
                       {"test_plan_evidence": "Without finding"},
                       {"source_paths": (SOURCE, SOURCE)}, {"write_authorized": 1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.plan(**kwargs)
