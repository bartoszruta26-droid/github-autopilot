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
        recorded=h.replace("NOT_RUN | — | —",f"PASS | 0.39.5 / {SHA} / CHAT_ANDROID / 2026-12-03T18:00:00Z | observed host record",1)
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


class GapPlanConsistencyTests(unittest.TestCase):
    def plan(self, missing=(2,3), completed=(1,)):
        return ("### H1 — host ("+str(len(missing))+")\n\n**ID:** "+
                ", ".join(f"E{x:02d}" for x in missing)+".\n\n"+
                "### M1 — local ("+str(len(completed))+", powiązania wykonane)\n\n**ID:** "+
                ", ".join(f"E{x:02d}" for x in completed)+".\n")

    def audit(self, plan):
        from autopilot.evidence_ledger import audit_gap_plan
        return audit_gap_plan(plan, {"mapped":373, "unmapped":2,
                                     "unmappedIds":["E02","E03"]})

    def test_exact_partition(self):
        result=self.audit(self.plan())
        self.assertEqual(result["unmapped"],2)
        self.assertEqual(result["completedLocal"],1)
        self.assertEqual(result["groups"],{"H1":2,"M1":1})

    def test_missing_and_unexpected_ids_rejected(self):
        for value in (self.plan((2,)),self.plan((2,4)),self.plan((2,3,4))):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.audit(value)

    def test_duplicate_and_noncanonical_ids_rejected(self):
        for value in (self.plan((2,2,3)),self.plan().replace("E02","E002"),
                      self.plan(completed=(2,)),self.plan(completed=(376,))):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.audit(value)

    def test_declared_count_and_duplicate_group_rejected(self):
        for value in (self.plan().replace("host (2)","host (3)"),
                      self.plan()+self.plan()):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.audit(value)

    def test_unfinished_local_group_cannot_disappear(self):
        value=self.plan().replace("### H1 — host (2)","### M2 — local (2)")
        self.assertEqual(self.audit(value)["groups"],{"M2":2,"M1":1})

    def test_incomplete_group_and_ungrouped_ids_rejected(self):
        for value in (self.plan().replace("**ID:** E02, E03.",""),
                      "**ID:** E04.\n"+self.plan(),
                      self.plan()+"\n### H2 — host (1)\n"):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.audit(value)

    def test_actual_gap_plan_matches_repository_ledger(self):
        from autopilot.evidence_ledger import audit_gap_plan
        directory=ROOT/"docs/verification"
        impl=audit_ledgers((directory/"LEGACY_IMPLEMENTATION_EVIDENCE.md").read_text(encoding="utf-8"),
                           (directory/"HOST_EVALUATION.md").read_text(encoding="utf-8"))["implementation"]
        report=audit_gap_plan((directory/"LEGACY_GAPS.md").read_text(encoding="utf-8"),impl)
        self.assertEqual(report["unmapped"],impl["unmapped"])


class HostEvidenceIdentityTests(unittest.TestCase):
    def record(self, identity, status="PASS", evidence="Observed controlled host run"):
        return host().replace("NOT_RUN | — | —",f"{status} | {identity} | {evidence}",1)

    def test_recorded_candidate_requires_exact_host_and_utc_timestamp(self):
        for suffix in ("", " / CHAT_ANDROID", " / 2026-12-03T18:00:00Z",
                       " / UNKNOWN / 2026-12-03T18:00:00Z",
                       " / CHAT_ANDROID / 2026-02-30T18:00:00Z",
                       " / CHAT_ANDROID / 2026-12-03T18:00:00+01:00",
                       " / CHAT_ANDROID / 2026-12-03T25:00:00Z",
                       " / CHAT_ANDROID / 2026-12-03T18:00:00Z extra"):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                audit_ledgers(implementation(row(1)),self.record(f"0.39.5 / {SHA}"+suffix))

    def test_baseline_version_not_candidate_evidence(self):
        for version in ("0.39.4","0.40.0","0.39.5-rc.1"):
            with self.subTest(version=version), self.assertRaises(ValueError):
                audit_ledgers(implementation(row(1)),self.record(
                    f"{version} / {SHA} / CHAT_WEB / 2026-12-03T18:00:00Z"))

    def test_exact_identity_for_supported_host_environments(self):
        for environment in ("CHAT_ANDROID","CHAT_IOS","CHAT_WEB","CHAT_DESKTOP","WORK"):
            with self.subTest(environment=environment):
                result=audit_ledgers(implementation(row(1)),self.record(
                    f"0.39.5 / {SHA} / {environment} / 2026-12-03T18:00:00Z"))
                self.assertEqual(result["host"]["reported"],1)

    def test_unobserved_environment_only_allowed_for_blocker(self):
        identity=f"0.39.5 / {SHA} / UNKNOWN / 2026-12-03T18:00:00Z"
        self.assertEqual(audit_ledgers(implementation(row(1)),self.record(
            identity,status="BLOCKED",evidence="Candidate host unavailable"))["host"]["reported"],1)
        with self.assertRaises(ValueError):
            audit_ledgers(implementation(row(1)),self.record(identity,status="FAIL"))

    def test_generic_placeholders_not_evidence(self):
        identity=f"0.39.5 / {SHA} / WORK / 2026-12-03T18:00:00Z"
        for evidence in ("N/A","TBD","NOT_RUN","none","unknown","-"):
            with self.subTest(evidence=evidence),self.assertRaises(ValueError):
                audit_ledgers(implementation(row(1)),self.record(identity,evidence=evidence))


class StageProvenanceTests(unittest.TestCase):
    def stage(self, stage=1, sha=SHA, run=101, job=201, attempt=1, count=1,
              total=1000, skipped=19, criterion=1):
        return (f"## Etap {stage} — fixture\n\n"
                f"Kod: {sha}; [CI {run}](https://github.com/bartoszruta26-droid/"
                f"github-autopilot/actions/runs/{run}); job {job}; próba {attempt}; "
                f"{count} powiązań; {total} testów, {skipped} pominiętych.\n\n"
                + row(criterion,sha=sha)+"\n")

    def audit(self, document):
        from autopilot.evidence_ledger import audit_stage_sources
        return audit_stage_sources(document)

    def test_exact_sources_and_counts(self):
        report=self.audit(self.stage()+self.stage(2,criterion=2))
        self.assertEqual(report["stages"],2)
        self.assertEqual(report["mapped"],2)
        self.assertEqual(report["distinctRuns"],1)

    def test_declared_count_or_test_totals_inconsistent(self):
        for doc in (self.stage(count=2),self.stage(skipped=1001),self.stage(total=0)):
            with self.subTest(doc=doc),self.assertRaises(ValueError):
                self.audit(doc)

    def test_link_must_match_stage_sha_and_run(self):
        for doc in (self.stage().replace("/blob/"+SHA,"/blob/"+"b"*40),
                    self.stage().replace("/runs/101","/runs/102")):
            with self.subTest(doc=doc),self.assertRaises(ValueError):
                self.audit(doc)

    def test_run_and_job_identity_cannot_conflict_across_stages(self):
        for doc in (self.stage()+self.stage(2,sha="b"*40,criterion=2),
                    self.stage()+self.stage(2,job=202,criterion=2),
                    self.stage()+self.stage(2,run=102,criterion=2),
                    self.stage()+self.stage(2,attempt=2,criterion=2)):
            with self.subTest(doc=doc),self.assertRaises(ValueError):
                self.audit(doc)

    def test_missing_header_duplicate_or_skipped_stage_rejected(self):
        for doc in (row(1),self.stage()+self.stage(1,criterion=2),
                    self.stage()+self.stage(3,criterion=2),
                    self.stage().replace("Kod:","Not provenance:"),
                    self.stage()+row(2)):
            with self.subTest(doc=doc),self.assertRaises(ValueError):
                self.audit(doc)

    def test_repository_stage_provenance_matches_every_mapping(self):
        from autopilot.evidence_ledger import audit_stage_sources
        directory=ROOT/"docs/verification"
        content=(directory/"LEGACY_IMPLEMENTATION_EVIDENCE.md").read_text(encoding="utf-8")
        impl=audit_ledgers(content,(directory/"HOST_EVALUATION.md").read_text(encoding="utf-8"))
        stages=audit_stage_sources(content)
        self.assertEqual(stages["mapped"],impl["implementation"]["mapped"])
        self.assertEqual(stages["distinctRuns"],len(impl["implementation"]["sourceCommits"]))


class HostRunbookConsistencyTests(unittest.TestCase):
    def plan(self):
        return ("### H1 — first (1)\n\n**ID:** E02.\n\n"
                "### H2 — second (1)\n\n**ID:** E03.\n\n"
                "### M1 — local (1, powiązania wykonane)\n\n**ID:** E01.\n")

    def book(self):
        return ("| ID | Grupa | Procedura | Wymagany dowód/warunek |\n"
                "|---|---|---|---|\n"
                "| E02 | H1 | Run first | Observe first |\n"
                "| E03 | H2 | Run second | Observe second |\n")

    def audit(self, document):
        from autopilot.evidence_ledger import audit_host_runbook
        report={"mapped":373,"unmapped":2,"unmappedIds":["E02","E03"]}
        return audit_host_runbook(document,self.plan(),report)

    def test_exact_host_partition(self):
        self.assertEqual(self.audit(self.book()),{"planned":2,"groups":{"H1":1,"H2":1}})

    def test_missing_extra_or_duplicate_scenarios_rejected(self):
        for value in (self.book().replace("| E03 | H2 | Run second | Observe second |\n",""),
                      self.book()+"| E04 | H2 | Extra | Evidence |\n",
                      self.book()+"| E02 | H1 | Duplicate | Evidence |\n",
                      self.book()+"| E01 | M1 | Completed local | Evidence |\n"):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.audit(value)

    def test_wrong_group_or_noncanonical_id_rejected(self):
        for value in (self.book().replace("E02 | H1","E02 | H2"),
                      self.book().replace("E02","E002"),
                      self.book().replace("E03","Ebad")):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.audit(value)

    def test_procedure_and_evidence_cannot_be_empty_or_placeholder(self):
        for label in (" ", "—", "TBD", "N/A"):
            for field in ("Run first","Observe first"):
                with self.subTest(label=label,field=field),self.assertRaises(ValueError):
                    self.audit(self.book().replace(field,label))

    def test_actual_runbook_matches_pending_host_groups(self):
        from autopilot.evidence_ledger import audit_host_runbook
        d=ROOT/"docs/verification"
        impl=audit_ledgers((d/"LEGACY_IMPLEMENTATION_EVIDENCE.md").read_text(encoding="utf-8"),
                           (d/"HOST_EVALUATION.md").read_text(encoding="utf-8"))["implementation"]
        report=audit_host_runbook((d/"HOST_RUNBOOK_0395.md").read_text(encoding="utf-8"),
                                  (d/"LEGACY_GAPS.md").read_text(encoding="utf-8"),impl)
        self.assertEqual(report["planned"],sum(report["groups"].values()))

class CandidateHostAuditTests(unittest.TestCase):
    def audit(self, document, **kw):
        from autopilot.evidence_ledger import audit_candidate_host
        return audit_candidate_host(document, **dict(dict(candidate_version="0.39.9-1",
                                    candidate_sha=SHA),**kw))

    def record(self, status="PASS", version="0.39.9-1", sha=SHA, environment="CHAT_WEB"):
        return host().replace("NOT_RUN | — | —",
            f"{status} | {version} / {sha} / {environment} / 2026-12-03T18:00:00Z | controlled host evidence",1)

    def test_empty_matrix_is_not_ready(self):
        report=self.audit(host())
        self.assertEqual(report["counts"], {"PASS":0,"FAIL":0,"BLOCKED":0,"NOT_RUN":447})
        self.assertFalse(report["allRecordedPass"])
        self.assertEqual(report["pendingIds"][0],"E01")

    def test_exact_candidate_status_and_remaining_ids(self):
        result=self.audit(self.record())
        self.assertEqual(result["counts"]["PASS"],1)
        self.assertEqual(result["pendingIds"][0],"E02")
        self.assertEqual(result["candidateSha"],SHA)
        self.assertFalse(result["allRecordedPass"])

    def test_stale_sha_or_version_cannot_be_reused(self):
        for text in (self.record(version="0.39.5"),self.record(sha="b"*40)):
            with self.subTest(text=text.splitlines()[0]),self.assertRaises(ValueError):
                self.audit(text)

    def test_unknown_environment_does_not_prove_pass(self):
        with self.assertRaises(ValueError):
            self.audit(self.record(environment="UNKNOWN"))
        self.assertEqual(self.audit(self.record(status="BLOCKED",environment="UNKNOWN"))["counts"]["BLOCKED"],1)

    def test_failure_is_not_pending_or_pass(self):
        result=self.audit(self.record(status="FAIL"))
        self.assertEqual(result["failedIds"],["E01"])
        self.assertEqual(result["counts"]["FAIL"],1)
        self.assertFalse(result["allRecordedPass"])

    def test_full_reported_pass_still_not_external_verification(self):
        doc=host().replace("NOT_RUN | — | —",
              f"PASS | 0.39.9-1 / {SHA} / CHAT_WEB / 2026-12-03T18:00:00Z | controlled evidence")
        result=self.audit(doc)
        self.assertTrue(result["allRecordedPass"])
        self.assertFalse(result["externallyVerified"])

    def test_reject_ambiguous_candidate_and_incomplete_matrix(self):
        for kw in (dict(candidate_version="main"),dict(candidate_version="0.39.9-01"),
                   dict(candidate_sha="main"),dict(candidate_sha=None)):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.audit(host(),**kw)
        with self.assertRaises(ValueError):
            self.audit("\n".join(host().splitlines()[:-1]))


    def test_numeric_hotfix_versions_preserve_exact_host_evidence_identity(self):
        for version in ("0.43.3-6.3","0.43.3-6.0","0.43.3-6.10"):
            with self.subTest(version=version):
                report=self.audit(self.record(version=version),candidate_version=version)
                self.assertEqual(report["candidateVersion"],version)
                self.assertEqual(report["counts"]["PASS"],1)
                self.assertFalse(report["externallyVerified"])
        with self.assertRaises(ValueError):
            self.audit(self.record(version="0.43.3-6.2"),candidate_version="0.43.3-6.3")

    def test_noncanonical_hotfix_candidate_versions_remain_invalid(self):
        for version in ("0.43.3-6.03","0.43.3-06.3","0.43.3-6.",
                        "0.43.3-6.rc","0.43.3-6.3+build","0.43.3-6.١"):
            with self.subTest(version=version),self.assertRaises(ValueError):
                self.audit(host(),candidate_version=version)
