import unittest
from sales import summarize


class ExtendedContract(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(summarize([]), (0, []))

    def test_multiple_conflicts(self):
        rows = [('z', 500), ('a', 100), ('z', 10), ('a', 1), ('b', 300)]
        self.assertEqual(summarize(rows), (300, ['a', 'z']))
        self.assertEqual(summarize(list(reversed(rows))), (300, ['a', 'z']))
