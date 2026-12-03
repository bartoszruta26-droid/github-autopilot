"""Historical implementation evidence must stay separate from host observations."""
from pathlib import Path
import unittest
from autopilot.evidence_ledger import audit_ledgers

SHA = "a" * 40
ROOT = Path(__file__).resolve().parents[1]


def row(number, module="test_example", method="test_case", sha=SHA, state="CI_TEST_OK"):
    return (f"| E{number:02d} | [{module}.{method}](https://github.com/"
            f"bartoszruta26-droid/github-autopilot/blob/{sha}/tests/{module}.py)"
            f" | {state} | Local test only. |")


def implementation(*rows, count=None):
    n = len(rows) if count is None else count
    return "\n".join((*rows, f"Łącznie: {n} z 375 historycznych scenariuszy mają "
        f"indywidualne powiązanie implementacyjne; {375-n} pozostają bez takiego wpisu."))


def host():
    return "\n".join(f"| E{i:02d} | Criterion {i} | NOT_RUN | — | — |" for i in range(1,448))


class EvidenceLedgerTests(unittest.TestCase):
    def test_counts_are_links_not_tasks_or_host_passes(self):
        report = audit_ledgers(implementation(row(1),row(2)),host())
        self.assertEqual(report["implementation"]["mapped"],2)
        self.assertEqual(report["implementation"]["distinctMethods"],1)
        self.assertEqual(report["implementation"]["unmapped"],373)
        self.assertEqual(report["host"],{"total":447,"notRun":447,"reported":0})

    def test_duplicate_or_out_of_range_implementation_ids_rejected(self):
        for value in (implementation(row(1),row(1)),implementation(row(0)),
                      implementation(row(376)),implementation(row(1).replace("E01","E001")),
                      implementation(row(1))+"\n"+row(2).replace("E02","Ebad")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit_ledgers(value,host())

    def test_count_mismatch_and_duplicate_summary_rejected(self):
        correct=implementation(row(1))
        for value in (implementation(row(1),count=2),correct+"\n"+correct.splitlines()[-1]):
            with self.subTest(value=value),self.assertRaises(ValueError):
                audit_ledgers(value,host())

    def test_mutable_source_and_module_mismatch_rejected(self):
        for value in (row(1,sha="main"),row(1).replace("/tests/test_example.py","/tests/test_other.py"),
                      row(1,state="PASS"),row(1).replace(" | Local test only. |"," |  |")):
            with self.subTest(value=value),self.assertRaises(ValueError):
                audit_ledgers(implementation(value),host())

    def test_host_missing_duplicate_or_noncanonical_ids_rejected(self):
        h=host()
        for value in ("\n".join(h.splitlines()[1:]),h+"\n"+h.splitlines()[0],
                      h.replace("| E01 |","| E001 |",1)):
            with self.subTest(size=len(value)),self.assertRaises(ValueError):
                audit_ledgers(implementation(row(1)),value)

    def test_ci_evidence_cannot_be_a_host_status(self):
        with self.assertRaises(ValueError):
            audit_ledgers(implementation(row(1)),host().replace("NOT_RUN","CI_TEST_OK",1))

    def test_recorded_host_status_requires_metadata_and_evidence(self):
        h=host()
        for value in (h.replace("NOT_RUN","PASS",1),
                      h.replace("NOT_RUN | — | —","NOT_RUN | 0.39.5 | claim",1),
                      h.replace("NOT_RUN | — | —",f"PASS | {SHA} | claim",1)):
            with self.subTest(value=value.splitlines()[0]),self.assertRaises(ValueError):
                audit_ledgers(implementation(row(1)),value)
        recorded=h.replace("NOT_RUN | — | —",f"PASS | 0.39.5 / {SHA} | observed host record",1)
        self.assertEqual(audit_ledgers(implementation(row(1)),recorded)["host"],
                         {"total":447,"notRun":446,"reported":1})

    def test_unmapped_ids_and_sources_are_explicit(self):
        report=audit_ledgers(implementation(row(1),row(3,sha="b"*40)),host())
        self.assertEqual(report["implementation"]["unmappedIds"][:3],["E02","E04","E05"])
        self.assertEqual(report["implementation"]["sourceCommits"],[SHA,"b"*40])


class RepositoryEvidenceLedgerTests(unittest.TestCase):
    def test_actual_repository_ledgers(self):
        directory=ROOT/"docs/verification"
        report=audit_ledgers((directory/"LEGACY_IMPLEMENTATION_EVIDENCE.md").read_text(encoding="utf-8"),
                             (directory/"HOST_EVALUATION.md").read_text(encoding="utf-8"))
        impl=report["implementation"]
        self.assertEqual(impl["mapped"]+impl["unmapped"],375)
        self.assertEqual(report["host"]["total"],447)
        self.assertEqual(len(impl["unmappedIds"]),impl["unmapped"])
        self.assertLessEqual(impl["distinctMethods"],impl["mapped"])
