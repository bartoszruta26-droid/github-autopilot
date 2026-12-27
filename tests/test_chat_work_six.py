import unittest
from pathlib import Path
import hashlib
import json

root = Path(__file__).resolve().parents[1]
plugin = root / 'chatgpt-plugin'
skills = plugin / 'skills'

class ChatWorkSix(unittest.TestCase):
    def test_controls(self):
        for name in ('github-batch-operator', 'autopilot-orchestrator', 'persistent-memory-manager'):
            body = (skills/name/'SKILL.md').read_text()
            for token in ('CHAT-WORK-EXECUTION-V2', 'niepotwierdzone', '3/5', 'Przy remisie'):
                self.assertIn(token, body)
        self.assertIn('CHAT-WORK-EXECUTION-V2', (root/'AGENTS.md').read_text())

    def test_modules(self):
        for name, rule in [('chat-change-summary','równym SHA'), ('chat-artifact-check','archiwum ZIP'), ('chat-run-comparison','brak danych')]:
            body = (skills/name/'SKILL.md').read_text()
            self.assertIn('name: '+name, body)
            self.assertIn('CHAT-WORK-EXECUTION-V2', body)
            self.assertIn(rule, body)

    def test_integrity(self):
        version = json.loads((plugin/'plugin.json').read_text())['version']
        self.assertEqual(version, json.loads((plugin/'.codex-plugin/plugin.json').read_text())['version'])
        for path in skills.rglob('*.md'):
            body, sep, marker = path.read_text().rpartition('<!-- AP-END ')
            if sep:
                digest = hashlib.sha256((body.rstrip()+'\n').encode()).hexdigest()[:12]
                self.assertEqual(marker.strip(), f'{version} {digest} -->', str(path))
