import unittest
from types import SimpleNamespace

import numpy as np
from expanded import Expanded
from scipy import sparse
from server import T


class MarketCountsTest(unittest.TestCase):
    def test_opposing_frontages_share_supply_before_entry(self):
        e = Expanded.__new__(Expanded)
        e.market_ids = ["west", "east", "separate"]
        e.comparison_groups = {"west": "block", "east": "block", "separate": "separate"}
        e.p = np.array([1500.0, 500.0, 700.0])
        # Two established dentists work across the joined frontages, one on each.
        e.staff = np.array([1.0, 1.0])
        e.s = np.array([1.0, 1.0, 0.0])
        w = sparse.csr_matrix([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.4, 0.6, 0.0]])
        e.build_group_shares(w)
        for team in (1, 3):
            np.testing.assert_allclose(e.base[team], [2000.0 * team / (2 + team)] * 2)
        np.testing.assert_allclose(e.base_pd, [1000.0, 1000.0])
        self.assertAlmostEqual(e.pool_totals(e.p)[e.zero_supply].sum(), 700.0)

    def test_market_ownership_including_non_candidate_markets_and_coaddressed_clinics(self):
        lon, lat = 129.0, 36.0
        adjacent = lon + 0.0001
        new_site = lon + 0.002
        alias = lon + 0.00022
        sites = np.array([T.transform(x, lat) for x in (lon, adjacent, lon + 0.004)])
        model = SimpleNamespace(
            sites=sites,
            groups=[
                {"id": "candidate", "sites": [0]},
                {"id": "other", "sites": [1]},
                {"id": "inactive", "sites": [2]},
            ],
        )
        e = Expanded.__new__(Expanded)
        e.market_ix = {"candidate": 0, "other": 1, "inactive": 2, "new": 3}
        e.rows = [
            {"market_id": "candidate"},
            {"market_id": "candidate", "market_change": "existing", "lon": alias, "lat": lat},
            {"market_id": "new", "market_change": "new", "lon": new_site, "lat": lat},
        ]
        e.facilities = [
            {"id": str(i), "code": code, "lon": x, "lat": lat}
            for i, (code, x) in enumerate(
                [
                    ("51", lon),
                    ("41", lon),
                    ("51", adjacent),
                    ("51", alias),
                    ("41", new_site),
                    ("51", lon + 0.004),
                ]
            )
        ]
        e.build_market_counts(model, [True, True, False, True])
        self.assertEqual(e.market_dental_counts, {"candidate": 2, "other": 2, "new": 1})


if __name__ == "__main__":
    unittest.main()
