"""AP-027: alternative YAML key spellings cannot conceal duplicate declarations."""
import unittest
from autopilot.skill_audit import audit_skill_library

ROOT="skills/example/SKILL.md"
def audit(extra):
    text="---\nname: example\ndescription: Example.\n"+extra+"\n---\nWorkflow."
    return {f["code"] for f in audit_skill_library({ROOT:text})["findings"]}

class FrontmatterAliasTests(unittest.TestCase):
    def test_name_aliases_cannot_hide_duplicate(self):
        for extra in ("name : other","name\t: other",'"name": other',"'name': other",
                      '"name" : other',"'name' : other"):
            with self.subTest(extra=extra):
                self.assertIn("SKILL_IDENTITY_MISMATCH",audit(extra))
    def test_description_aliases_cannot_hide_duplicate(self):
        for extra in ("description : other",'"description": other',"'description' : other"):
            with self.subTest(extra=extra):
                self.assertIn("AMBIGUOUS_DESCRIPTION",audit(extra))
    def test_comments_and_nested_keys_not_counted(self):
        self.assertEqual(audit("# name : other\nmetadata:\n  name: nested\n  description: nested"),set())
    def test_noncanonical_key_alone_is_not_accepted(self):
        for field in ('"name": example',"name : example"):
            row={ROOT:"---\n"+field+"\ndescription: Example.\n---\n"}
            self.assertIn("SKILL_IDENTITY_MISMATCH",{f["code"] for f in audit_skill_library(row)["findings"]})
