import unittest
from scripts.benchmark import compare, rank


class Benchmark(unittest.TestCase):
    def test_order(self):
        base = [10, 10, 11]
        fast = compare(base, [4, 5, 6], 3, "low")
        risky = compare(base, [1, 2, 3], 10, "high")
        noise = compare(base, [9, 10, 11], 1, "low")
        slow = compare(base, [12, 13, 14], 2, "low")
        self.assertEqual(fast["percent_saved"], 50)
        self.assertEqual(fast["estimated_s_per_day"], 15)
        self.assertEqual(rank([noise, risky, fast]), [fast, risky, noise])
        self.assertEqual(noise["outcome"], "inconclusive")
        self.assertEqual(slow["outcome"], "slower")
        with self.assertRaises(ValueError):
            compare(base, [1], 1, "low")
