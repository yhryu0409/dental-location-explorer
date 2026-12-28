"""Compare independent openings through pooled markets and residential origins."""

from dataclasses import dataclass

import numpy as np
from destination_wide import team_fractions
from scipy import sparse


def _matrix(values):
    matrix = sparse.csr_matrix(values, dtype=float, copy=True)
    matrix.eliminate_zeros()
    if not np.isfinite(matrix.data).all() or (matrix.data < 0).any():
        raise ValueError("expected finite, nonnegative weights")
    return matrix


def _vector(values, size):
    vector = np.asarray(values, dtype=float)
    if vector.shape != (size,) or not np.isfinite(vector).all() or (vector < 0).any():
        raise ValueError("expected a nonnegative vector of the declared size")
    return vector


@dataclass(frozen=True)
class EntryScores:
    """Each element is the total team share for one hypothetical opening."""

    pooled: np.ndarray
    direct: np.ndarray
    destination: np.ndarray
    team: int

    @property
    def blend(self):
        return (self.pooled + self.direct) / 2

    @property
    def per_dentist(self):
        return self.blend / self.team


class EntryScenarios:
    """Fix geography at baseline, then vary population and entrant headcount.

    Rows of proximity correspond to existing practices followed by candidate
    sites. Rows of allocation correspond to origins. Its columns are pooled
    markets. A row sum below one leaves a share outside the modeled system.
    """

    def __init__(self, proximity, population, allocation, staff, hub_weights, purpose=0.20):
        k = _matrix(proximity)
        self.allocation = _matrix(allocation)
        origins, markets = self.allocation.shape
        self.population = _vector(population, origins)
        self.retained = self.allocation.sum(axis=1).A1
        if (self.retained > 1 + 1e-10).any() or not 0 <= purpose <= 1:
            raise ValueError("invalid population share")
        if k.shape[1] != origins or not 0 < len(staff) < k.shape[0]:
            raise ValueError("expected practices and candidates on the same origin grid")
        staff = _vector(staff, len(staff))
        normalizer = k @ self.population
        if (normalizer <= 0).any():
            raise ValueError("site without baseline residential support")
        # One dentist has one unit of capacity, including any outside share.
        direct = sparse.diags(1 / normalizer) @ k
        pooled = direct @ sparse.diags(self.population) @ self.allocation
        n = len(staff)
        self.direct, self.pooled = direct[n:], pooled[n:]
        self.origin_supply = direct[:n].T @ staff
        self.market_supply = pooled[:n].T @ staff
        self.purpose = purpose
        weights = _vector(hub_weights, markets)
        if not np.isclose(weights.sum(), 1, atol=1e-10, rtol=0):
            raise ValueError("destination weights must sum to one")
        # Destination flows stay fixed when a housing scenario changes local demand.
        self.hubs = weights * purpose * (self.population @ self.retained)

    def evaluate(self, team=1, population=None):
        if team not in (1, 2, 3):
            raise ValueError("expected one, two or three entrants")
        p = self.population if population is None else _vector(population, len(self.population))
        market_share = team_fractions(self.pooled, self.market_supply, team)
        origin_share = team_fractions(self.direct, self.origin_supply, team)
        destination = market_share @ self.hubs
        local = (1 - self.purpose) * p
        pooled = market_share @ (self.allocation.T @ local) + destination
        direct = origin_share @ (self.retained * local) + destination
        return EntryScores(pooled, direct, destination, team)
