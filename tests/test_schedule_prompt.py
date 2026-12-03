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
