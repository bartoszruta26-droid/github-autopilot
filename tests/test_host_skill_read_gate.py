import unittest
from autopilot.host_skill_read_gate import host_skill_read_gate

DIGEST = 'a' * 64

def receipt(host, **updates):
    return dict(host=host, skill='probe', plugin_id='p1', release_id='r1',
                source='native', outcome='READ_OK', sha256=DIGEST) | updates

class HostSkillReadGateTests(unittest.TestCase):
    def gate(self, *rows):
        return host_skill_read_gate('p1', 'r1', {'probe': DIGEST}, rows)

    def test_requires_chat_not_work(self):
        self.assertTrue(self.gate(receipt('chat'))['verified'])
        self.assertTrue(self.gate(receipt('chat'), receipt('work', outcome='READ_ERROR'))['verified'])
        self.assertFalse(self.gate(receipt('work'))['verified'])

    def test_historical_cross_host_evidence_is_explicit(self):
        args = ('p1', 'r1', {'probe': DIGEST})
        self.assertTrue(host_skill_read_gate(*args, [receipt('chat'), receipt('work')],
                        required_hosts=('chat', 'work'))['verified'])
        self.assertFalse(host_skill_read_gate(*args, [receipt('chat')],
                         required_hosts=('chat', 'work'))['verified'])

    def test_invalid_host_requirements(self):
        for hosts in ((), ('work',), ('chat', 'chat'), ('chat', 'unknown'), 'chat'):
            with self.subTest(hosts=hosts), self.assertRaises(ValueError):
                host_skill_read_gate('p1', 'r1', {'probe': DIGEST}, [],
                                     required_hosts=hosts)

    def test_package_read_is_not_native_read(self):
        self.assertFalse(self.gate(receipt('chat', source='package'), receipt('work'))['verified'])

    def test_wrong_release_identity_or_bytes(self):
        for update in ({'release_id': 'r0'}, {'plugin_id': 'p2'}, {'sha256': 'b'*64}):
            with self.subTest(update=update):
                self.assertFalse(self.gate(receipt('chat', **update), receipt('work'))['verified'])

    def test_error_and_duplicate_never_pass(self):
        self.assertFalse(self.gate(receipt('chat', outcome='READ_ERROR'), receipt('work'))['verified'])
        self.assertFalse(self.gate(receipt('chat'), receipt('chat'), receipt('work'))['verified'])

    def test_each_expected_skill_required(self):
        self.assertFalse(host_skill_read_gate('p1', 'r1', {'probe': DIGEST, 'second': DIGEST},
                        [receipt('chat'), receipt('work')])['verified'])

    def test_no_empty_matrix(self):
        with self.assertRaises(ValueError):
            host_skill_read_gate('p1', 'r1', {}, [])


class ChatInstructionTests(unittest.TestCase):
    def setUp(self):
        import json
        from pathlib import Path
        self.root = Path(__file__).resolve().parents[1] / "chatgpt-plugin"
        self.version = json.loads((self.root / "plugin.json").read_text())["version"]
        self.primary = self.root / "skills/github-batch-operator"
        self.text = (self.primary / "SKILL.md").read_text(encoding="utf-8")

    def test_primary_startup_order(self):
        order = ["host-execution-contract", "default-profile", "bootstrap", "initialization"]
        line = next(x for x in self.text.splitlines() if x.startswith("START-ORDER:"))
        indices = [line.index("references/" + name + ".md") for name in order]
        self.assertEqual(indices, sorted(indices))
        self.assertIn("CHAT-READ-V1", self.text[:1800])
        self.assertIn("Nie uruchamiaj kolejki", self.text[:2200])

    def test_packaged_resource_integrity(self):
        from autopilot.host_skill_read_gate import inspect_instruction
        paths = [self.primary / "SKILL.md", self.root / "skills/autopilot-orchestrator/SKILL.md"]
        paths.extend(self.primary / "references" / (name + ".md") for name in
                     ("host-execution-contract", "default-profile", "bootstrap",
                      "initialization", "auto-x3", "verification"))
        for path in paths:
            with self.subTest(path=path):
                data = path.read_text(encoding="utf-8")
                self.assertEqual(inspect_instruction(data, self.version), "TEXT_COMPLETE")
                self.assertEqual(inspect_instruction(data[:-10], self.version), "PARTIAL")
                self.assertEqual(inspect_instruction(data[5:], self.version), "CONTENT_MISMATCH")
                self.assertEqual(inspect_instruction(data, "other"), "VERSION_MISMATCH")

    def test_diagnostic_cannot_substitute_for_observed_chat(self):
        result = host_skill_read_gate("p1", "r1", {"probe": DIGEST},
                                      [receipt("chat", outcome="TEXT_COMPLETE")])
        self.assertFalse(result["verified"])
