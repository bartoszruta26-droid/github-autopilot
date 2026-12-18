"""Static packaging acceptance; not proof of native host execution."""
from pathlib import Path
import unittest

PLUGIN = Path(__file__).resolve().parents[1] / "chatgpt-plugin"


class ChatWorkSkillPolicyTests(unittest.TestCase):
    def test_every_skill_embeds_current_execution_guard(self):
        skills = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
        self.assertGreaterEqual(len(skills), 27)
        for skill in skills:
            with self.subTest(skill=skill.parent.name):
                guard = (skill.parent / "references/chat-only-operation.md").read_text(encoding="utf-8").strip()
                self.assertIn("CHAT-WORK-EXECUTION-V2", guard)
                self.assertIn("Never launch, switch to or delegate to another session.", guard)
                self.assertIn(guard, skill.read_text(encoding="utf-8"))
                self.assertTrue((skill.parent / "agents/openai.yaml").is_file())
