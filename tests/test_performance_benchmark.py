import unittest
from autopilot.performance_benchmark import fixture,reference_keys

class BenchmarkTests(unittest.TestCase):
    def test_fixture_identity_and_unique_count(self):
        for size in (3,9,27):
            rows,digest=fixture(size,unique_count=3)
            self.assertEqual(len(rows),size)
            self.assertEqual(len(reference_keys(rows)),3)
            self.assertEqual(fixture(size,unique_count=3)[1],digest)
        self.assertNotEqual(fixture(9,unique_count=3)[1],fixture(9,unique_count=4)[1])

    def test_fixture_rejects_unbounded_or_invalid_sizes(self):
        for a,b in ((0,1),(3,4),(True,1),(10001,1)):
            with self.subTest(a=a,b=b), self.assertRaises(ValueError):
                fixture(a,unique_count=b)
