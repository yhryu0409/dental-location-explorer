import unittest

from comparison_groups import comparison_groups


class ComparisonGroupsTest(unittest.TestCase):
    def test_multiple_buildings_and_order_independence(self):
        markets = {
            "a": [(0, 0), (0, 20), (0, 20)],
            "b": [(80, 0), (80, 20)],
            "single": [(40, 0)],
            "empty": [],
            "far": [(400, 0), (400, 20)],
        }
        a, groups = comparison_groups(markets)
        self.assertEqual(a["a"], a["b"])
        self.assertNotEqual(a["a"], a["single"])
        self.assertNotEqual(a["a"], a["far"])
        self.assertEqual(set(a), set(markets))
        self.assertEqual(groups[a["a"]], ["a", "b"])
        self.assertEqual((a, groups), comparison_groups(dict(reversed(list(markets.items())))))

    def test_chain_cannot_grow_beyond_complete_link(self):
        markets = {str(i): [(i * 90, 0), (i * 90, 20)] for i in range(6)}
        mapping, groups = comparison_groups(markets)
        self.assertNotEqual(mapping["0"], mapping["5"])
        for group in groups.values():
            self.assertLessEqual((max(map(int, group)) - min(map(int, group))) * 90, 300)

    def test_large_existing_footprint_not_extended(self):
        markets = {"a": [(0, 0), (0, 10), (650, 0)], "b": [(80, 0), (80, 10)]}
        mapping, _ = comparison_groups(markets)
        self.assertNotEqual(mapping["a"], mapping["b"])

    def test_centroid_near_but_footprints_apart(self):
        markets = {"a": [(-200, 0), (200, 0)], "b": [(0, -200), (0, 200)]}
        mapping, _ = comparison_groups(markets)
        self.assertNotEqual(mapping["a"], mapping["b"])


if __name__ == "__main__":
    unittest.main()
