from pathlib import Path
import unittest

skills = Path(__file__).resolve().parents[1] / 'chatgpt-plugin/skills'
batch = skills/'github-batch-operator'

class AstraSession(unittest.TestCase):
    def test_routes_after_startup(self):
        self.assertIn("VERIFY-WATCHDOG-V1", (batch/"SKILL.md").read_text()[:5000])
        for path in (batch/'SKILL.md', skills/'autopilot-orchestrator/SKILL.md'):
            body = path.read_text()
            self.assertLess(body.index('START-ORDER:'), body.index('## ASTRA-SESSION-V1'))
            self.assertIn('CHAT-READ-V1', body[:1800])
            self.assertIn('Nie uruchamiaj kolejki', body[:2200])
            self.assertIn('bez AUTO, zapisów', body)
            self.assertIn('adaptive-reasoning', body)

    def test_host_evidence(self):
        for path in (batch/'references/host-execution-contract.md', skills/'adaptive-reasoning/SKILL.md'):
            body = path.read_text()
            for rule in ('ASTRA-SESSION-V1', 'model niepotwierdzony', 'Astra sprawdź możliwości'):
                self.assertIn(rule, body)
        for rule in ('Odczyt nie potwierdza zapisu', 'UNKNOWN', 'przed ponowieniem', 'bez zmiany planu'):
            self.assertIn(rule, body)
