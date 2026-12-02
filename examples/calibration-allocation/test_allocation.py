import itertools
import unittest
from allocation import reserve
from baseline import reserve as old_reserve


class ReservationTests(unittest.TestCase):
    def test_normal_legacy(self):
        for fn in (reserve, old_reserve):
            self.assertEqual(fn({"a": 2}, [("a", 1)]), (True, {"a": 1}))
            self.assertEqual(fn({"a": 2}, [("a", 3)]), (False, {"a": 2}))

    def test_atomicity_discriminates_baseline(self):
        initial = {"a": 2, "b": 1}
        request = [("a", 1), ("b", 2)]
        self.assertNotEqual(old_reserve(initial, request), (False, initial))
        self.assertEqual(reserve(initial, request), (False, initial))

    def test_exhaustive_small_domain(self):
        for a, b, x, y in itertools.product(range(3), range(3), range(1, 4), range(1, 4)):
            initial = {"a": a, "b": b}
            for request in ([("a", x), ("b", y)], [("b", y), ("a", x)]):
                before = request.copy()
                expected = (True, {"a": a-x, "b": b-y}) if a >= x and b >= y else (False, initial)
                self.assertEqual(reserve(initial, request), expected)
                self.assertEqual(initial, {"a": a, "b": b})
                self.assertEqual(request, before)

    def test_invalid_requests(self):
        initial = {"a": 2}
        for request in ([], [("a", 1), ("a", 1)], [("a", True)], [("a", 0)],
                        [("a", -1)], [("a", 1.5)], [("unknown", 1)], [([], 1)],
                        [("a", 1), ("unknown", 1)], [("a",)], None):
            with self.subTest(request=request):
                self.assertEqual(reserve(initial, request), (False, initial))

    def test_invalid_inventory(self):
        for initial in ({"a": True}, {"a": -1}, {"": 1}, {"a": 1.2}, []):
            with self.assertRaises(ValueError):
                reserve(initial, [("a", 1)])

    def test_result_does_not_alias_inventory(self):
        for request in ([("a", 1)], [("a", 3)]):
            initial = {"a": 2}
            _, remaining = reserve(initial, request)
            remaining["a"] = 99
            self.assertEqual(initial, {"a": 2})


if __name__ == "__main__":
    unittest.main()
