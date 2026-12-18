from pathlib import Path
import unittest

class ResumePolicy(unittest.TestCase):
    def test_entry_points_and_contract_agree(self):
        skills = Path(__file__).resolve().parents[1] / 'chatgpt-plugin/skills'
        batch = skills / 'github-batch-operator'
        policies = set()
        for path in (skills/'autopilot-orchestrator/SKILL.md', batch/'SKILL.md',
                     batch/'references/default-profile.md', batch/'references/host-execution-contract.md'):
            body = path.read_text().split('## AUTO-RESUME-V1')[1].split('\n\n', 3)[1:3]
            body = " ".join(body)
            policies.add(body)
            for rule in ('3–8', 'łącznie N', 'Po ósmym', '15/30/60', 'nextCheckAt',
                         'nie wysyłaj duplikatu', 'nie zwiększają licznika'):
                self.assertIn(rule, body)
        self.assertEqual(len(policies), 1)
