import unittest
from autopilot import schedule_prompt

HEADER = '@GitHub AutoPilot @GitHub @Superpowers\n\n'
LEGACY = ('PONAWIANIE NIEUDANEGO KROKU W TYM SAMYM PRZEBIEGU\n'
          'W DEBUG podaj numer próby i jej wynik, w dotychczasowym krótkim formacie.\n\n'
          'DEBUG PRZY NIEPOWODZENIU (maks. 3 krótkie wiersze)\n'
          'Nie nadpisuj.\n\n')
SCOPE = 'Kontynuuj prace w repozytorium owner/repo.\nNie zmieniaj uprawnień.\n'

class SchedulePromptTests(unittest.TestCase):
    def test_exact_legacy_cap_removed_and_scope_preserved(self):
        prompt = HEADER + LEGACY + SCOPE
        migrated = schedule_prompt.migrate_prompt(prompt)
        self.assertIn('VERBOSE 3 / DEBUG 3', migrated)
        self.assertNotIn('maks. 3 krótkie wiersze', migrated)
        self.assertNotIn('w dotychczasowym krótkim formacie', migrated)
        self.assertTrue(migrated.endswith(SCOPE))
        self.assertIn('Nie nadpisuj.', migrated)
        self.assertEqual(schedule_prompt.migrate_prompt(migrated), migrated)

    def test_without_cap(self):
        self.assertTrue(schedule_prompt.migrate_prompt(HEADER + SCOPE).endswith(SCOPE))

    def test_conflicting_explicit_level_needs_review(self):
        for level in ('VERBOSE 1', 'DEBUG 0', 'VERBOSE 2'):
            with self.subTest(level=level), self.assertRaises(ValueError):
                schedule_prompt.migrate_prompt(HEADER + level + '\n' + SCOPE)

    def test_unrelated_or_ambiguous_prompt_rejected(self):
        for prompt in ('Unrelated instruction', HEADER + LEGACY + LEGACY + SCOPE,
                       HEADER + 'AUTOPILOT-START-V2\n' + SCOPE):
            with self.subTest(prompt=prompt), self.assertRaises(ValueError):
                schedule_prompt.migrate_prompt(prompt)

    def test_plan_protects_against_stale_prompt(self):
        prompt = HEADER + LEGACY + SCOPE
        fingerprint = schedule_prompt.prompt_sha256(prompt)
        with self.assertRaises(ValueError):
            schedule_prompt.plan_migration(prompt + 'changed', expected_sha256=fingerprint)
        result = schedule_prompt.plan_migration(prompt, expected_sha256=fingerprint)
        self.assertEqual(result['beforeSha256'], fingerprint)
        self.assertEqual(result['afterSha256'], schedule_prompt.prompt_sha256(result['prompt']))
        self.assertTrue(result['changed'])
        self.assertFalse(schedule_prompt.plan_migration(result['prompt'], expected_sha256=result['afterSha256'])['changed'])

    def test_full_integration_header_preserved(self):
        full = '@GitHub AutoPilot @GitHub @Superpowers @Replit @Context7\n\n'
        prompt = full + SCOPE
        migrated = schedule_prompt.migrate_prompt(prompt)
        self.assertTrue(migrated.startswith(full))
        self.assertTrue(migrated.endswith(SCOPE))
        self.assertEqual(schedule_prompt.migrate_prompt(migrated), migrated)
        self.assertEqual(schedule_prompt.plan_migration(prompt,
            expected_sha256=schedule_prompt.prompt_sha256(prompt))['prompt'], migrated)


    def test_browseract_full_header_is_preserved(self):
        full = '@GitHub AutoPilot @GitHub @Superpowers @Replit @Context7 @BrowserAct\n\n'
        prompt = full + SCOPE
        migrated = schedule_prompt.migrate_prompt(prompt)
        self.assertTrue(migrated.startswith(full))
        self.assertTrue(migrated.endswith(SCOPE))
        self.assertEqual(schedule_prompt.migrate_prompt(migrated), migrated)

    def test_crlf_prompt_preserves_line_endings_and_scope(self):
        full = '@GitHub AutoPilot @GitHub @Superpowers @Replit @Context7 @BrowserAct\r\n\r\n'
        scope = SCOPE.replace('\n', '\r\n')
        prompt = full + scope
        migrated = schedule_prompt.migrate_prompt(prompt)
        self.assertTrue(migrated.startswith(full))
        self.assertTrue(migrated.endswith(scope))
        self.assertNotIn('\n', migrated.replace('\r\n', ''))
        self.assertEqual(schedule_prompt.migrate_prompt(migrated), migrated)

    def test_crlf_migration_keeps_original_short_header(self):
        header = HEADER.replace('\n', '\r\n')
        scope = SCOPE.replace('\n', '\r\n')
        migrated = schedule_prompt.migrate_prompt(header + scope)
        self.assertTrue(migrated.startswith(header))
        self.assertTrue(migrated.endswith(scope))
        self.assertEqual(schedule_prompt.migrate_prompt(migrated), migrated)

    def test_unrecognized_plugin_suffix_requires_review(self):
        prompt = '@GitHub AutoPilot @GitHub @Superpowers @Replit @Context7 @Unknown\n\n' + SCOPE
        with self.assertRaises(ValueError):
            schedule_prompt.migrate_prompt(prompt)

    def test_browseract_header_does_not_override_lower_debug_level(self):
        prompt = '@GitHub AutoPilot @GitHub @Superpowers @Replit @Context7 @BrowserAct\n\nDEBUG 1\n' + SCOPE
        with self.assertRaises(ValueError):
            schedule_prompt.migrate_prompt(prompt)



class V5AddendumTests(unittest.TestCase):
    def proposal(self, prompt):
        return schedule_prompt.propose_v5_addendum(
            prompt, expected_sha256=schedule_prompt.prompt_sha256(prompt))

    def test_v3_scope_bytes_and_reporting_preserved(self):
        original = HEADER + "AUTOPILOT-START-V3 — WYKONANIE PRZED RAPORTEM\n"
        scope = "VERBOSE 3 / DEBUG 3\nCel 18, do 45 minut.\n" + SCOPE
        result = self.proposal(original + scope)
        self.assertEqual(result["prompt"], original + schedule_prompt.V5_BLOCK + scope)
        self.assertTrue(result["requiresAuthorization"])
        self.assertTrue(result["changed"])
        self.assertFalse(self.proposal(result["prompt"])["changed"])

    def test_all_known_headers_and_crlf(self):
        for header in (schedule_prompt.HEADER, schedule_prompt.FULL_HEADER,
                       schedule_prompt.BROWSER_HEADER):
            for sep in ("\n", "\r\n"):
                with self.subTest(header=header, sep=sep):
                    prompt = (header + "AUTOPILOT-START-V3\n" + SCOPE).replace("\n", sep)
                    proposal = self.proposal(prompt)["prompt"]
                    self.assertEqual(proposal.replace(
                        schedule_prompt.V5_BLOCK.replace("\n", sep), "", 1), prompt)
                    self.assertFalse(self.proposal(proposal)["changed"])

    def test_stale_fingerprint_rejected(self):
        prompt = HEADER + "AUTOPILOT-START-V3\n" + SCOPE
        with self.assertRaises(ValueError):
            schedule_prompt.propose_v5_addendum(
                prompt + "changed", expected_sha256=schedule_prompt.prompt_sha256(prompt))

    def test_unrelated_or_ambiguous_prompt_rejected(self):
        for body in ("AUTOPILOT-START-V2\n" + SCOPE,
                     "AUTOPILOT-START-V3\nAUTOPILOT-START-V3\n" + SCOPE,
                     "AUTOPILOT-START-V3\nEXECUTION-GATE-V5\n" + SCOPE,
                     "AUTOPILOT-START-V3\n", "other\n" + SCOPE,
                     "AUTOPILOT-START-V3\nAUTOPILOT-START-V2\n" + SCOPE):
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.proposal(HEADER + body)

    def test_mixed_line_endings_and_unknown_header_rejected(self):
        for prompt in (HEADER + "AUTOPILOT-START-V3\r\n" + SCOPE,
                       "@Unknown\n\nAUTOPILOT-START-V3\n" + SCOPE):
            with self.subTest(prompt=prompt), self.assertRaises(ValueError):
                self.proposal(prompt)

    def test_tampered_existing_addendum_rejected(self):
        prompt = HEADER + "AUTOPILOT-START-V3\n" + SCOPE
        proposal = self.proposal(prompt)["prompt"]
        with self.assertRaises(ValueError):
            self.proposal(proposal.replace("NO_VERIFIED_WORK", "SUCCESS"))


class V6HistoricalMigrationTests(unittest.TestCase):
    def proposal(self, prompt):
        return schedule_prompt.propose_v6_addendum(
            prompt, expected_sha256=schedule_prompt.prompt_sha256(prompt))

    def test_exact_legacy_versions_update_without_touching_scope(self):
        for old in (schedule_prompt._V6_LEGACY_1, schedule_prompt._V6_LEGACY_2):
            for prefix in (schedule_prompt.BLOCK,
                           "AUTOPILOT-START-V3 — WYKONANIE\n" + schedule_prompt.V5_BLOCK):
                for sep in ("\n", "\r\n"):
                    with self.subTest(old=old[:100], prefix=prefix[:30], sep=sep):
                        scope = "VERBOSE 2 / DEBUG 2\nJawnie 32 min, 180 s.\n" + SCOPE
                        before = (HEADER + prefix + old + scope).replace("\n", sep)
                        expected = (HEADER + prefix + schedule_prompt.V6_BLOCK + scope).replace("\n", sep)
                        result = self.proposal(before)
                        self.assertEqual(result["prompt"], expected)
                        self.assertTrue(result["requiresAuthorization"])
                        self.assertFalse(self.proposal(expected)["changed"])

    def test_modified_historical_block_is_not_silently_overwritten(self):
        prompt = HEADER + schedule_prompt.BLOCK + schedule_prompt._V6_LEGACY_1.replace(
            "45 min", "46 min") + SCOPE
        with self.assertRaises(ValueError):
            self.proposal(prompt)

    def test_duplicate_or_scope_missing_is_rejected(self):
        for tail in ("", schedule_prompt.V6_BLOCK + SCOPE):
            with self.assertRaises(ValueError):
                self.proposal(HEADER + schedule_prompt.BLOCK + schedule_prompt._V6_LEGACY_2 + tail)
