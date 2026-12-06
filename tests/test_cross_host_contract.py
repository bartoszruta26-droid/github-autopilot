"""Static and migration regressions for a uniform host execution contract."""
import unittest
from pathlib import Path
from autopilot import schedule_prompt

ROOT=Path(__file__).resolve().parents[1]
SKILL=ROOT/"chatgpt-plugin/skills/github-batch-operator"
MARKER="HOST-EXECUTION-CONTRACT-V6"


class ContractTests(unittest.TestCase):
    def test_every_primary_entrypoint_references_current_contract(self):
        paths=[ROOT/"BOOTSTRAP.md",ROOT/"CUSTOM_INSTRUCTIONS.md",
               SKILL/"SKILL.md",SKILL/"references/bootstrap.md",
               SKILL/"references/scheduled-bootstrap.md",
               SKILL/"references/default-profile.md",
               SKILL/"references/continuity.md",SKILL/"references/reporting.md",
               SKILL/"references/recovery.md"]
        for path in paths:
            with self.subTest(path=path):
                self.assertIn(MARKER,path.read_text(encoding="utf-8")[:6000])
        canonical=(SKILL/"references/host-execution-contract.md").read_text(encoding="utf-8")
        for marker in ("CLOCK-PREFIX-V2","TIME_UNKNOWN","VERBOSE 4","DEBUG 4",
                       "45 min","35 min","480 s","3 próby","PENDING_CI","DIRECT_GITHUB",
                       "NATIVE","FALLBACK","HOST_LIMIT","OBSERVE_CLOCK"):
            self.assertIn(marker,canonical)

    def test_old_defaults_are_not_stated_as_current_in_bootstrap(self):
        text=(ROOT/"CUSTOM_INSTRUCTIONS.md").read_text(encoding="utf-8")
        self.assertNotIn("Domyślnie VERBOSE 3 i DEBUG 3",text)
        self.assertNotIn("Pakiet domyślnie stosuje VERBOSE 3 i DEBUG 3",text)
        self.assertNotIn("Samo VERBOSE lub DEBUG oznacza poziom 3",text)

    def test_schedule_migration_preserves_exact_scope_and_old_explicit_levels(self):
        scope="VERBOSE 2 / DEBUG 3\nCel 18, do 45 minut.\nRepo: owner/project\n"
        for sep in ("\n","\r\n"):
            for header in (schedule_prompt.HEADER,schedule_prompt.FULL_HEADER,schedule_prompt.BROWSER_HEADER):
                for block in (schedule_prompt.BLOCK,
                              schedule_prompt.V3_MARKER+"\n",
                              schedule_prompt.V3_MARKER+"\n"+schedule_prompt.V5_BLOCK):
                    prompt=(header+block+scope).replace("\n",sep)
                    with self.subTest(sep=sep,header=header,block=block[:20]):
                        result=schedule_prompt.propose_v6_addendum(prompt,
                            expected_sha256=schedule_prompt.prompt_sha256(prompt))
                        self.assertTrue(result["requiresAuthorization"])
                        self.assertTrue(result["changed"])
                        self.assertEqual(result["prompt"].replace(
                            schedule_prompt.V6_BLOCK.replace("\n",sep),"",1),prompt)
                        self.assertFalse(schedule_prompt.propose_v6_addendum(result["prompt"],
                            expected_sha256=result["afterSha256"])["changed"])

    def test_ambiguous_migration_or_stale_fingerprint_rejected(self):
        prompt=schedule_prompt.HEADER+schedule_prompt.V3_MARKER+"\nRepo owner/project\n"
        for body in (prompt+MARKER+"\n",prompt+schedule_prompt.V3_MARKER+"\n",
                     prompt.replace(schedule_prompt.V3_MARKER,schedule_prompt.MARKER),
                     prompt.replace("\nRepo","\r\nRepo")):
            with self.subTest(body=body),self.assertRaises(ValueError):
                schedule_prompt.propose_v6_addendum(body,expected_sha256=schedule_prompt.prompt_sha256(body))
        with self.assertRaises(ValueError):
            schedule_prompt.propose_v6_addendum(prompt+"changed",expected_sha256=schedule_prompt.prompt_sha256(prompt))
