import unittest
from autopilot.skill_generator import plan_skill


class SkillGeneratorTests(unittest.TestCase):
    def test_pure_scaffold_does_not_mutate_inventory(self):
        existing = {"skills/old/SKILL.md": "old"}
        result = plan_skill("new-profile", "A focused profile", "Verify before write.", existing)
        self.assertEqual(list(result), ["skills/new-profile/SKILL.md"])
        self.assertIn("name: new-profile", next(iter(result.values())))
        self.assertEqual(existing, {"skills/old/SKILL.md": "old"})

    def test_existing_directory_case_insensitive(self):
        for p in ("skills/new-profile/SKILL.md", "skills/NEW-PROFILE/reference.md", "skills/new-profile"):
            with self.subTest(p=p), self.assertRaises(ValueError):
                plan_skill("new-profile", "Focused profile", "Evidence.", {p: "old"})

    def test_invalid_names(self):
        for n in ("../escape", "Upper", "a--b", "con", "nul", "com1", "a" * 65, ""):
            with self.subTest(n=n), self.assertRaises(ValueError):
                plan_skill(n, "Focused profile", "Evidence.", {})

    def test_reject_frontmatter_injection_and_ambiguous_scalars(self):
        for d in ("Text\n---\nname: override", "Text: value", "# comment", "x # y",
                  "!!str text", '"quoted"', "x\x7f", " "):
            with self.subTest(d=d), self.assertRaises(ValueError):
                plan_skill("new-profile", d, "Evidence.", {})

    def test_missing_reference_is_not_a_valid_scaffold(self):
        with self.assertRaises(ValueError):
            plan_skill("new-profile", "Focused profile", "Read references/missing.md", {})

    def test_blank_body_and_invalid_inventory(self):
        with self.assertRaises(ValueError):
            plan_skill("new-profile", "Focused profile", " ", {})
        with self.assertRaises(ValueError):
            plan_skill("new-profile", "Focused profile", "Evidence.", [])

    def test_implicit_yaml_scalars_and_ancestor_collision(self):
        for name in ("yes", "true", "null", "on"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                plan_skill(name, "A focused profile", "Evidence.", {})
        for d in ("true", "NULL", "Yes", "2026-12-04", "123", ".inf"):
            with self.subTest(d=d), self.assertRaises(ValueError):
                plan_skill("new-profile", d, "Evidence.", {})
        with self.assertRaises(ValueError):
            plan_skill("new-profile", "Focused profile", "Evidence.", {"skills": "file"})

    def test_reject_invalid_existing_paths(self):
        for path in ("skills/../other", "skills//x", "skills/x.", "skills/x\\y"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                plan_skill("new-profile", "Focused profile", "Evidence.", {path: "old"})
