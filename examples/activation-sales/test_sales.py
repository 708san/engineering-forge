import unittest
from sales import summarize


class Contract(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(summarize([('a', 200), ('b', 300)]), (500, []))

    def test_duplicate(self):
        self.assertEqual(summarize([('a', 200), ('a', 200)]), (200, []))

    def test_conflict(self):
        rows = [('a', 200), ('a', 500), ('b', 300)]
        self.assertEqual(summarize(rows), (300, ['a']))
        self.assertEqual(summarize(list(reversed(rows))), (300, ['a']))

    def test_invalid(self):
        for row in [('a', -1), ('a', 1.5), ('a', True), ('', 1)]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                summarize([row])
