import unittest

import numpy as np
from entry_scenarios import EntryScenarios
from scipy.sparse import csr_matrix


class EntryTests(unittest.TestCase):
    def test_one_market_two_incumbents_identical_entrants(self):
        m = EntryScenarios([[1], [1], [1]], [3000], [[0.75]], [2], [1])
        for team in (1, 2, 3):
            score = m.evaluate(team)
            expected = 2250 * team / (2 + team)
            for view in [score.direct, score.pooled, score.blend]:
                np.testing.assert_allclose(view, [expected, expected])
            np.testing.assert_allclose(score.per_dentist, 2250 / (2 + team))
            np.testing.assert_allclose(score.destination, 0.2 * expected)

    def test_origin_and_pool_disagree_when_competition_is_localized(self):
        # No incumbent reaches origin 2. One pooled market reaches both.
        m = EntryScenarios(
            csr_matrix([[1, 0], [0, 1]]), [100, 200], [[1], [1]], [1], [1], purpose=0
        )
        np.testing.assert_allclose(m.evaluate().direct, 200)
        np.testing.assert_allclose(m.evaluate().pooled, 150)
        np.testing.assert_allclose(m.evaluate().blend, 175)

    def test_local_housing_change_keeps_destination_component_fixed(self):
        m = EntryScenarios([[1, 1], [1, 0]], [500, 500], np.eye(2), [1], [0.5, 0.5])
        base = m.evaluate()
        growth = m.evaluate(population=[750, 500])
        np.testing.assert_allclose(base.destination, growth.destination)
        self.assertGreater(growth.per_dentist[0], base.per_dentist[0])
        np.testing.assert_allclose(m.evaluate().blend, base.blend)

    def test_bad_inputs_fail_before_scoring(self):
        args = [[[1], [1]], [100], [[1]], [1], [1]]
        for i, value in enumerate([[[1], [0]], [np.nan], [[1.01]], [-1], [0.9]]):
            with self.subTest(i=i), self.assertRaises(ValueError):
                EntryScenarios(*args[:i], value, *args[i + 1 :])
        with self.assertRaises(ValueError):
            EntryScenarios(*args).evaluate(team=0)
