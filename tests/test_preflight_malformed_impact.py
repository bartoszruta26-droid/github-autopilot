import unittest
from autopilot.test_selection import select_preflight


class MalformedImpactTests(unittest.TestCase):
    def select(self, impact, **overrides):
        options = dict(suites=['lint', 'unit', 'integration'], mandatory=['lint'],
                       path_to_suites={'a.py': ['unit']}, mapping_complete=True)
        options.update(overrides)
        return select_preflight(impact, **options)

    def assert_full(self, impact):
        result = self.select(impact)
        self.assertEqual(result['action'], 'FULL_PREFLIGHT')
        self.assertEqual(result['suites'], ['lint', 'unit', 'integration'])
        self.assertIs(result['fullCIRequired'], True)

    def test_none_impact(self):
        self.assert_full(None)

    def test_list_impact(self):
        self.assert_full([])

    def test_scalar_impact(self):
        self.assert_full('unknown')

    def test_list_path(self):
        self.assert_full({'action': 'ADVISORY_IMPACT', 'paths': [[]]})

    def test_dict_path(self):
        self.assert_full({'action': 'ADVISORY_IMPACT', 'paths': [{}]})

    def test_blank_path(self):
        self.assert_full({'action': 'ADVISORY_IMPACT', 'paths': [' ']})

    def test_mixed_paths(self):
        self.assert_full({'action': 'ADVISORY_IMPACT', 'paths': ['a.py', {}]})

    def test_unhashable_mapping_item(self):
        with self.assertRaises(ValueError):
            self.select({}, path_to_suites={'a.py': [[]]})

    def test_whitespace_mapping_key(self):
        with self.assertRaises(ValueError):
            self.select({}, path_to_suites={' ': ['unit']})

    def test_valid_selection(self):
        result = self.select({'action': 'ADVISORY_IMPACT', 'paths': ['a.py']})
        self.assertEqual(result['suites'], ['lint', 'unit'])
        self.assertIs(result['fullCIRequired'], True)
