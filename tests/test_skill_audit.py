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

    def test_nested_reference_resolves_relative_to_containing_document(self):
        files = {ROOT: BASE + '[first](references/nested/first.md)',
                 'skills/example/references/nested/first.md': '[second](./second.md)',
                 'skills/example/references/nested/second.md': 'Done.'}
        self.assertEqual(audit_skill_library(files)['findings'], [])

    def test_markdown_anchor_and_query_not_part_of_filename(self):
        files = {ROOT: BASE + '[first](references/first.md#section)',
                 'skills/example/references/first.md': 'Done.'}
        self.assertEqual(audit_skill_library(files)['findings'], [])

    def test_external_links_are_not_internal_even_with_query(self):
        files = {ROOT: BASE + '[external](https://example.org/?file=references/missing.md)'}
        self.assertEqual(audit_skill_library(files)['findings'], [])

    def test_explicit_parent_escape_reported(self):
        files = {ROOT: BASE + '[escape](../../outside.md)'}
        self.assertIn('REFERENCE_OUTSIDE_SKILL',
                      {f['code'] for f in audit_skill_library(files)['findings']})

    def test_duplicate_description_reported(self):
        files = {ROOT: BASE.replace('description: Example workflow.', 
                      'description: First\ndescription: Second')}
        self.assertIn('AMBIGUOUS_DESCRIPTION',
                      {f['code'] for f in audit_skill_library(files)['findings']})

    def test_invalid_json_reference_reported(self):
        files = {ROOT: BASE + 'Read references/config.json',
                 'skills/example/references/config.json': '{"bad": }'}
        self.assertIn('INVALID_JSON',
                      {f['code'] for f in audit_skill_library(files)['findings']})

    def test_crlf_frontmatter_matches_skill_identity(self):
        files = {ROOT: BASE.replace("\n", "\r\n") + "Workflow."}
        self.assertEqual(audit_skill_library(files)["findings"], [])

    def test_duplicate_keys_and_nonfinite_json_rejected(self):
        for value in ('{"key":1,"key":2}', '{"value":NaN}',
                      '{"value":Infinity}', '{"nested":{"a":1,"a":2}}'):
            with self.subTest(value=value):
                files = {ROOT: BASE + "Read references/config.json",
                         "skills/example/references/config.json": value}
                self.assertIn("INVALID_JSON",
                              {f["code"] for f in audit_skill_library(files)["findings"]})

    def test_prose_reference_cannot_escape_skill(self):
        files = {ROOT: BASE + "Read references/../../outside.md"}
        self.assertIn("REFERENCE_OUTSIDE_SKILL",
                      {f["code"] for f in audit_skill_library(files)["findings"]})

    def test_delete_control_character_in_path_rejected(self):
        with self.assertRaises(ValueError):
            audit_skill_library({ROOT: BASE, "skills/example/references/a\x7f.md": "x"})

    def test_nonfinite_exponents_are_rejected(self):
        for value in ('{"n":1e309}', '{"n":-1e309}', '{"nested":[1e309]}'):
            with self.subTest(value=value):
                files = {ROOT: BASE + "Read references/config.json",
                         "skills/example/references/config.json": value}
                self.assertIn("INVALID_JSON",
                              {f["code"] for f in audit_skill_library(files)["findings"]})

    def test_finite_exponents_are_accepted(self):
        files = {ROOT: BASE + "Read references/config.json",
                 "skills/example/references/config.json": '{"n":1e308}'}
        self.assertEqual(audit_skill_library(files)["findings"], [])

    def test_malformed_duplicate_name_cannot_hide_behind_valid_name(self):
        for extra in ("name: Upper", 'name: "other"', "name:", "name: example # comment",
                      "name: [other]"):
            with self.subTest(extra=extra):
                content = BASE.replace("name: example\n", "name: example\n" + extra + "\n")
                findings = audit_skill_library({ROOT: content})["findings"]
                self.assertIn("SKILL_IDENTITY_MISMATCH", {f["code"] for f in findings})

    def test_name_trailing_horizontal_whitespace_is_accepted(self):
        self.assertEqual(audit_skill_library({ROOT: BASE.replace(
            "name: example\n", "name: example \t\n")})["findings"], [])

    def test_orphan_skill_directory_not_hidden_by_valid_skill(self):
        files = {ROOT: BASE, "skills/orphan/guide.md": "Unlinked document."}
        result = audit_skill_library(files)
        self.assertIn({"code": "MISSING_SKILL_ROOT", "path": "skills/orphan",
                       "target": "skills/orphan/SKILL.md"}, result["findings"])
        self.assertEqual(result["skills"], 1)

    def test_reference_only_directory_requires_root(self):
        result = audit_skill_library({"skills/orphan/references/a.md": "Text."})
        self.assertEqual({f["code"] for f in result["findings"]},
                         {"NO_SKILL_ROOT", "MISSING_SKILL_ROOT", "UNREACHABLE_REFERENCE"})

    def test_library_level_readme_is_not_a_skill_directory(self):
        result = audit_skill_library({ROOT: BASE, "skills/README.md": "Overview."})
        self.assertEqual(result["findings"], [])

    def test_case_equivalent_filenames_collide(self):
        files = {ROOT: BASE + "Read references/first.md",
                 "skills/example/references/first.md": "Text.",
                 "skills/example/references/First.md": "Text."}
        self.assertIn("PORTABLE_PATH_COLLISION",
                      {f["code"] for f in audit_skill_library(files)["findings"]})

    def test_case_equivalent_directory_prefixes_collide(self):
        files = {ROOT: BASE,
                 "skills/example/references/Foo/a.md": "Text.",
                 "skills/example/references/foo/b.md": "Text."}
        matches = [f for f in audit_skill_library(files)["findings"]
                   if f["code"] == "PORTABLE_PATH_COLLISION"]
        self.assertEqual(matches, [{"code": "PORTABLE_PATH_COLLISION",
            "path": "skills/example/references/foo", "target": "skills/example/references/Foo"}])

    def test_canonically_equivalent_unicode_paths_collide(self):
        files = {ROOT: BASE, "skills/example/references/café.md": "Text.",
                 "skills/example/references/cafe\u0301.md": "Text."}
        self.assertIn("PORTABLE_PATH_COLLISION",
                      {f["code"] for f in audit_skill_library(files)["findings"]})

    def test_distinct_portable_paths_do_not_collide(self):
        files = {ROOT: BASE + "Read references/a.md and references/b.md",
                 "skills/example/references/a.md": "Text.",
                 "skills/example/references/b.md": "Text."}
        self.assertEqual(audit_skill_library(files)["findings"], [])
