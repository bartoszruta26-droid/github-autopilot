import unittest
from pathlib import Path
from autopilot.skill_generator import plan_skill, plan_skill_package, SESSION_POLICY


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

    def test_inventory_rejects_nonportable_components(self):
        for part in ("NUL.md", "con.txt", "COM¹", "lpt².json", "bad?name",
                     "bad*name", 'bad"name', "bad|name", "bad<name", "bad>name",
                     "\ud800", "name "):
            with self.subTest(part=part), self.assertRaises(ValueError):
                plan_skill("new-profile", "Focused profile", "Evidence.",
                           {"skills/old/" + part: "old"})

    def test_existing_inventory_case_and_unicode_collisions_are_rejected(self):
        for first, second in (
                ("skills/Old/a.md", "skills/old/b.md"),
                ("skills/old/Café.md", "skills/old/Cafe\u0301.md"),
                ("skills/old/A.md", "skills/old/a.md")):
            with self.subTest(first=first, second=second), self.assertRaises(ValueError):
                plan_skill("new-profile", "Focused profile", "Evidence.",
                           {first: "old", second: "old"})

    def test_existing_inventory_file_directory_collision_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "conflicts with a directory"):
            plan_skill("new-profile", "Focused profile", "Evidence.",
                       {"skills/old/reference": "file",
                        "skills/old/reference/guide.md": "document"})

    def test_portable_unrelated_inventory_allows_new_skill(self):
        existing = {"skills/old/SKILL.md": "old",
                    "skills/old/references/żółć.md": "guide",
                    "assets/logo.svg": "logo"}
        result = plan_skill("new-profile", "Focused profile", "Evidence.", existing)
        self.assertEqual(list(result), ["skills/new-profile/SKILL.md"])
        self.assertEqual(len(existing), 3)

    def test_new_skill_gets_exact_chat_only_policy(self):
        value = next(iter(plan_skill("new-profile", "Focused profile", "Verify evidence.", {}).values()))
        self.assertEqual(value.count("## CHAT-WORK-EXECUTION-V2"), 1)
        self.assertIn(SESSION_POLICY, value)

    def test_explicit_external_host_dependency_rejected(self):
        for body in ("Delegate to Work.", "Use WORK_NATIVE.", "Start Computer Use.", "Use Codex.", "Start a separate agent session.", SESSION_POLICY):
            with self.subTest(body=body), self.assertRaises(ValueError):
                plan_skill("new-profile", "Focused profile", body, {})
        with self.assertRaises(ValueError):
            plan_skill("new-profile", "Requires Work", "Verify evidence.", {})

    def test_every_packaged_skill_has_canonical_policy(self):
        root = Path(__file__).resolve().parents[1] / "chatgpt-plugin" / "skills"
        paths = sorted(root.glob("*/SKILL.md"))
        self.assertGreaterEqual(len(paths), 27)
        for path in paths:
            with self.subTest(path=path):
                text = path.read_text(encoding="utf-8")
                self.assertEqual(text.count("## CHAT-WORK-EXECUTION-V2"), 1)
                self.assertIn(SESSION_POLICY, text)

    def test_complete_scaffold_has_dual_product_metadata(self):
        existing = {"skills/old/SKILL.md": "old"}
        result = plan_skill_package("new-profile", "Focused profile", "Verify evidence.", existing)
        prefix = "skills/new-profile/"
        self.assertEqual(set(result), {prefix + "SKILL.md", prefix + "agents/openai.yaml",
                                      prefix + "references/chat-only-operation.md"})
        self.assertEqual(result[prefix + "agents/openai.yaml"], "policy:\n  allow_implicit_invocation: true\n")
        self.assertEqual(result[prefix + "references/chat-only-operation.md"], SESSION_POLICY + "\n")
        self.assertIn("references/chat-only-operation.md", result[prefix + "SKILL.md"])
        self.assertEqual(existing, {"skills/old/SKILL.md": "old"})

    def test_complete_scaffold_rejects_external_host_instructions(self):
        with self.assertRaises(ValueError):
            plan_skill_package("new-profile", "Focused profile", "Use Codex.", {})

    def test_all_packaged_skills_have_dual_product_metadata_and_reference(self):
        root = Path(__file__).resolve().parents[1] / "chatgpt-plugin" / "skills"
        paths = sorted(root.glob("*/SKILL.md"))
        self.assertGreaterEqual(len(paths), 27)
        for path in paths:
            with self.subTest(path=path):
                meta = (path.parent / "agents" / "openai.yaml").read_text(encoding="utf-8")
                self.assertEqual(meta.count("policy:"), 1)
                self.assertEqual(meta.split("policy:", 1)[1].strip(), "allow_implicit_invocation: true")
                ref = path.parent / "references" / "chat-only-operation.md"
                self.assertEqual(ref.read_text(encoding="utf-8").strip(), SESSION_POLICY)

    def test_package_accepts_its_own_policy_reference(self):
        body = "Read references/chat-only-operation.md before proceeding."
        result = plan_skill_package("new-profile", "Focused profile", body, {})
        self.assertIn(body, result["skills/new-profile/SKILL.md"])
        with self.assertRaises(ValueError):
            plan_skill("new-profile", "Focused profile", body, {})

    def test_package_still_rejects_missing_reference(self):
        with self.assertRaises(ValueError):
            plan_skill_package("new-profile", "Focused profile", "Read references/missing.md", {})
