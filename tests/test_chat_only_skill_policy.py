"""Static packaging acceptance, not proof of actual Chat execution."""
import json
from pathlib import Path
import unittest

PLUGIN = Path(__file__).resolve().parents[1] / 'chatgpt-plugin'


class ChatOnlySkillPolicyTests(unittest.TestCase):
    def test_every_skill_has_chat_product_and_guard(self):
        skills = sorted((PLUGIN / 'skills').glob('*/SKILL.md'))
        self.assertGreaterEqual(len(skills), 26)
        for skill in skills:
            with self.subTest(skill=skill.parent.name):
                text = skill.read_text(encoding='utf-8')
                guard = (skill.parent / 'references/chat-only-operation.md').read_text(encoding='utf-8')
                self.assertIn('CHAT-ONLY-EXECUTION-V1', text)
                self.assertIn(guard, text)
                self.assertIn('Do not start, switch to, delegate to, resume or require Work', guard)
                self.assertEqual((skill.parent / 'agents/openai.yaml').read_text(encoding='utf-8'),
                                 'policy:\n  products:\n    - CHAT\n')

    def test_manifests_and_primary_version_agree(self):
        p = json.loads((PLUGIN / 'plugin.json').read_text(encoding='utf-8'))
        c = json.loads((PLUGIN / '.codex-plugin/plugin.json').read_text(encoding='utf-8'))
        self.assertEqual(p['version'], c['version'])
        self.assertEqual(p['extensions']['com.openai']['interface'], c['interface'])
        self.assertIn('# AutoPilot ' + p['version'],
                      (PLUGIN / 'skills/github-batch-operator/SKILL.md').read_text(encoding='utf-8'))
