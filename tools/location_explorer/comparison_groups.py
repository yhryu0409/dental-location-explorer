"""Group adjacent commercial sites for shared dental competition and ranking.

This is a proximity heuristic, not a road-network or physical barrier assessment.
Only pairs with multiple distinct sites near one another can join; a complete-link
center bound and a footprint bounding-box bound limit chaining.
"""

from hashlib import sha256

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist

NEAR_M = 100.0
CENTER_M = 300.0
EXTENT_M = 600.0
MIN_SITES = 2


def comparison_groups(market_sites):
    """Return (market -> group, group -> sorted markets) for all active markets.

    Coordinates must be projected in meters. Duplicate coordinates within a
    market represent one building site; singleton/empty markets remain separate.
    """
    keys = sorted(market_sites)
    if not keys:
        return {}, {}
    points = []
    for key in keys:
        unique = sorted({tuple(p) for p in market_sites[key]})
        a = np.asarray(unique, dtype=float).reshape(-1, 2)
        if not np.isfinite(a).all():
            raise ValueError("non-finite comparison site")
        points.append(a)
    nonempty = [i for i, a in enumerate(points) if len(a)]
    centers = {i: points[i].mean(axis=0) for i in nonempty}
    edges = []
    if nonempty:
        tree = cKDTree(np.array([centers[i] for i in nonempty]))
        for a, b in tree.query_pairs(CENTER_M):
            i, j = nonempty[a], nonempty[b]
            if len(points[i]) < MIN_SITES or len(points[j]) < MIN_SITES:
                continue
            d = cdist(points[i], points[j])
            if (
                np.count_nonzero(d.min(axis=1) <= NEAR_M) >= MIN_SITES
                and np.count_nonzero(d.min(axis=0) <= NEAR_M) >= MIN_SITES
            ):
                edges.append((float(d.min()), keys[i], keys[j], i, j))
    parents = list(range(len(keys)))
    members = {i: [i] for i in range(len(keys))}

    def find(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for _, _, _, i, j in sorted(edges):
        ri, rj = find(i), find(j)
        if ri == rj:
            continue
        combined = members[ri] + members[rj]
        # All market centers must be close, not just consecutive links.
        if (
            np.max(
                cdist(
                    np.array([centers[k] for k in combined]),
                    np.array([centers[k] for k in combined]),
                )
            )
            > CENTER_M
        ):
            continue
        all_sites = np.concatenate([points[k] for k in combined])
        # Bounding box diagonal is a conservative bound on all building distances.
        if np.linalg.norm(np.ptp(all_sites, axis=0)) > EXTENT_M:
            continue
        parents[rj] = ri
        members[ri] = combined
        del members[rj]
    market_to_group, group_to_markets = {}, {}
    for indices in members.values():
        markets = sorted(keys[i] for i in indices)
        # Length prefixes prevent ambiguous concatenations.
        digest = sha256("".join(f"{len(k)}:{k}" for k in markets).encode()).hexdigest()[:16]
        gid = "cg-" + digest
        if gid in group_to_markets:
            raise ValueError("comparison group ID collision")
        group_to_markets[gid] = markets
        market_to_group.update({k: gid for k in markets})
    return market_to_group, group_to_markets
