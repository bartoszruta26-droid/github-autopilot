import unittest

from autopilot.android_bridge_protocol import decode_message


class StrictWireTests(unittest.TestCase):
    def test_invalid_lexical_inputs(self):
        cases = [b'{"a":true}', b'{"a":null}', b'{"a":false}',
                 b'{"a":{"b":{}}}', b'{"a":{"b":{"c":1}}}',
                 b'{"a":9223372036854775808}', b'{"a":-9223372036854775809}',
                 b'{"a":"\\u0080"}', b'{"\\u007f":1}', b'{"a":"\\ud800"}',
                 '{"a":"ż"}'.encode(), b'{"a":"\x7f"}']
        for raw in cases:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    decode_message(raw)

    def test_valid_lexical_inputs(self):
        cases = [b'{}', b'{"a":{"b":1}}', b'{"a":-9223372036854775808}',
                 b'{"a":9223372036854775807}', b'{"a":"\\u0061"}', b'{"a":"\\n"}']
        for raw in cases:
            with self.subTest(raw=raw):
                self.assertIsInstance(decode_message(raw), dict)
