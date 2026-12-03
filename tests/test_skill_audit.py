import unittest
from autopilot.skill_audit import audit_skill_library

ROOT = 'skills/example/SKILL.md'
BASE = '---\nname: example\ndescription: Example workflow.\n---\n'

class SkillAuditTests(unittest.TestCase):
    def test_valid_reference_graph(self):
        files = {ROOT: BASE + 'Read references/first.md',
                 'skills/example/references/first.md': 'Read second.md',
                 'skills/example/references/second.md': 'Read first.md'}
        result = audit_skill_library(files)
        self.assertEqual(result['findings'], [])
        self.assertEqual(result['skills'], 1)
        self.assertEqual(result['documents'], 3)

    def test_missing_and_unreachable(self):
        files = {ROOT: BASE + 'Read references/missing.md',
                 'skills/example/references/orphan.md': 'Unlinked'}
        result = audit_skill_library(files)
        self.assertEqual({f['code'] for f in result['findings']},
                         {'MISSING_REFERENCE', 'UNREACHABLE_REFERENCE'})

    def test_invalid_identity_and_empty_document(self):
        files = {ROOT: BASE.replace('name: example', 'name: other') + 'Read references/empty.md',
                 'skills/example/references/empty.md': ' '}
        result = audit_skill_library(files)
        self.assertEqual({f['code'] for f in result['findings']},
                         {'SKILL_IDENTITY_MISMATCH', 'EMPTY_DOCUMENT'})

    def test_invalid_input_rejected(self):
        for files in ({'../secret.md': 'x'}, {'skills/example/../SKILL.md': 'x'}, {ROOT: b'x'}):
            with self.subTest(files=files), self.assertRaises(ValueError):
                audit_skill_library(files)

    def test_no_external_url_resolution(self):
        files = {ROOT: BASE + 'See https://example.org/references/missing.md'}
        self.assertEqual(audit_skill_library(files)['findings'], [])

    def test_sentence_punctuation_is_not_part_of_reference(self):
        files = {ROOT: BASE + 'Read references/first.md. Next step.',
                 'skills/example/references/first.md': 'Read second.md.',
                 'skills/example/references/second.md': 'Done.'}
        self.assertEqual(audit_skill_library(files)['findings'], [])
