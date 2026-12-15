import unittest
from autopilot.host_skill_read_gate import host_skill_read_gate

DIGEST = 'a' * 64

def receipt(host, **updates):
    return dict(host=host, skill='probe', plugin_id='p1', release_id='r1',
                source='native', outcome='READ_OK', sha256=DIGEST) | updates

class HostSkillReadGateTests(unittest.TestCase):
    def gate(self, *rows):
        return host_skill_read_gate('p1', 'r1', {'probe': DIGEST}, rows)

    def test_requires_chat_only_by_default(self):
        self.assertTrue(self.gate(receipt('chat'))['verified'])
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
