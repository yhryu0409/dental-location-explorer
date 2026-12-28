"""Nationwide resident-equivalent scenarios with supplementary commercial destinations."""

import gzip
import json
import threading
from collections import Counter, defaultdict
from functools import lru_cache

import numpy as np
from commercial_clusters import footprint_owners
from comparison_groups import comparison_groups
from data_paths import ROOT
from destination_wide import attraction, choice, config, team_fractions
from scipy import sparse
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist
from server import T, read, sha


def dentist_distribution(per_doctor, doctors, valid):
    """National distribution for a randomly selected reported working dentist."""
    values = np.repeat(per_doctor[valid], doctors[valid].astype(int))
    if not len(values):
        raise ValueError("no evaluable incumbent dentists")
    return {
        "weighting": "dentist",
        "dentists": len(values),
        "institutions": int(valid.sum()),
        "per_doctor": {f"p{p}": float(np.percentile(values, p)) for p in (10, 25, 50, 75, 90)},
    }


def practice_shares(weights, supply, staff):
    """Each row is one doctor's availability, including the hypothetical entrants."""
    n = len(staff)
    positive = supply > 0
    inverse_supply = np.divide(1.0, supply, out=np.zeros_like(supply), where=positive)
    entrants = {team: team_fractions(weights[n:], supply, team) for team in (1, 3)}
    incumbent = weights[:n].multiply(inverse_supply).tocsr()
    return entrants, incumbent


class Expanded:
    def __init__(self, model, pointer):
        base = ROOT / "research/candidate_model"
        self.release = pointer["release_id"]
        if not self.release.isalnum() or pointer["path"] != f"releases/{self.release}":
            raise ValueError("invalid expanded model pointer")
        path = base / pointer["path"]
        if sha(path / "audit.json") != pointer["audit_sha256"]:
            raise ValueError("expanded audit mismatch")
        audit = read(path / "audit.json")
        clusters_dir = ROOT / "research/medical_clusters"
        if (
            read(clusters_dir / "latest.json")["sha256"] != audit["pins"]["clusters"]
            or sha(model.release) != audit["pins"]["model"]
        ):
            raise ValueError("expanded baseline inputs changed")
        for name, digest in audit["files"].items():
            if sha(path / name) != digest:
                raise ValueError("expanded asset hash mismatch")
        self.market_ids = read(path / "market_ids.json")
        self.market_ix = {key: i for i, key in enumerate(self.market_ids)}
        ids = read(path / "candidate_ids.json")
        nodes = read(path / "nodes.json")
        self.rows = [nodes[k] for k in ids]
        self.ids = ids
        self.facilities = read(path / "facilities.json")
        self.previous = model.clusters().data["candidates"]
        cp = ROOT / "research/candidate_points"
        sup = read(cp / "latest.json")
        if (
            sup["sha256"] != audit["pins"]["supplemental"]
            or sha(cp / sup["release_path"]) != sup["sha256"]
        ):
            raise ValueError("expanded supplementary source mismatch")
        pts = read(cp / sup["release_path"])["points"]
        self.points = {p["id"]: p for p in pts}
        if set(ids) != set(self.previous) | set(self.points):
            raise ValueError("expanded candidate layer mismatch")

        W = sparse.load_npz(path / "supply_weights.npz").tocsr()
        with np.load(path / "population_supply.npz") as z:
            self.p, self.s = z["population"], z["supply"]
            anchors, keep = z["anchors"], z["keep"]
        with np.load(path / "wide_inputs.npz") as z:
            self.grid, self.mass = z["origin_xy"], z["mass"]
            self.source_population = float(z["source_population"])
            self.outside = float(z["outside_total"])
        n = len(self.facilities)
        if W.shape != (n + len(ids), len(self.market_ids)) or len(self.p) != len(self.market_ids):
            raise ValueError("expanded weight dimension mismatch")
        self.staff = np.array([r["doctors"] for r in self.facilities], dtype=float)
        if (
            np.any(~np.isfinite(self.staff))
            or np.any(self.staff < 0)
            or np.any(self.staff != self.staff.astype(int))
        ):
            raise ValueError("missing or invalid dental workforce")
        np.testing.assert_allclose(W[:n].T @ self.staff, self.s, rtol=0, atol=1e-7)
        np.testing.assert_allclose(self.mass.sum(), self.p.sum(), rtol=0, atol=0.01)
        np.testing.assert_allclose(
            self.mass.sum() + self.outside, self.source_population, rtol=0, atol=0.01
        )
        entrant, incumbent = practice_shares(W, self.s, self.staff)
        self.valid = np.array([not r.get("pending", False) for r in self.facilities]) & (
            self.staff > 0
        )
        base = {k: f @ self.p for k, f in entrant.items()}
        base_pd = incumbent @ self.p
        for i, row in enumerate(self.rows):
            for k, field in ((1, "one"), (3, "three")):
                if row.get(field) is not None and abs(row[field] - base[k][i]) > 0.02:
                    raise ValueError("entrant score order mismatch")
        for i, row in enumerate(self.facilities):
            if row.get("per_doctor") is not None and abs(row["per_doctor"] - base_pd[i]) > 0.02:
                raise ValueError("incumbent score order mismatch")
        self.build_hubs(model, anchors, keep)
        self.build_market_counts(model, keep)
        self.build_group_shares(W)
        self.build_competition()
        self.lock = threading.RLock()
        # Scope caches to one snapshot so a refresh can release its predecessor.
        self.route = lru_cache(maxsize=4)(self.route)
        self._evaluate = lru_cache(maxsize=2)(self._evaluate)
        self._wire = lru_cache(maxsize=2)(self._wire)

    def build_market_counts(self, model, keep):
        """Count each observed dental institution once across all retained markets."""
        sites = defaultdict(set)
        active = {key for key, i in self.market_ix.items() if keep[i]}
        for group in model.groups:
            if group["id"] in active:
                for point in model.sites[group["sites"]]:
                    sites[tuple(point)].add(group["id"])
        for row in self.rows:
            # An alternate entrant in an old footprint does not expand its boundary.
            if row.get("market_change") == "new" and row["market_id"] in active:
                sites[T.transform(row["lon"], row["lat"])].add(row["market_id"])
        if len({f["id"] for f in self.facilities}) != len(self.facilities):
            raise ValueError("duplicate dental institution identifier")
        if any(f["code"] not in ("41", "51") for f in self.facilities):
            raise ValueError("unexpected medical institution type in dental snapshot")
        xy = np.array([T.transform(f["lon"], f["lat"]) for f in self.facilities])
        owners, _ = footprint_owners(np.asarray(list(sites)), list(sites.values()), xy)
        counts = Counter(market for market in owners if market is not None)
        self.market_dental_counts = {market: counts[market] for market in active}
        market_sites = {market: set() for market in active}
        for point, markets in sites.items():
            for market in markets:
                market_sites[market].add(point)
        self.comparison_groups, self.comparison_members = comparison_groups(market_sites)
        self.comparison_counts = {
            group: sum(self.market_dental_counts[market] for market in members)
            for group, members in self.comparison_members.items()
        }
        if sum(self.comparison_counts.values()) != sum(counts.values()):
            raise ValueError("comparison groups changed total institution count")

    def build_group_shares(self, weights):
        # Retain inactive raw columns in the conservation checks, without publishing
        # them as selectable markets. Each active market enters exactly one pool.
        labels = [self.comparison_groups.get(market, market) for market in self.market_ids]
        _, self.pool_index = np.unique(labels, return_inverse=True)
        n_market = len(labels)
        membership = sparse.csr_matrix((np.ones(n_market), (np.arange(n_market), self.pool_index)))
        pooled_weights = (weights @ membership).tocsr()
        pooled_weights.eliminate_zeros()
        np.testing.assert_allclose(
            pooled_weights.sum(axis=1).A1, weights.sum(axis=1).A1, rtol=0, atol=1e-9
        )
        self.pool_supply = self.pool_totals(self.s)
        np.testing.assert_allclose(
            pooled_weights[: len(self.staff)].T @ self.staff, self.pool_supply, rtol=0, atol=1e-7
        )
        self.entrant, self.incumbent = practice_shares(pooled_weights, self.pool_supply, self.staff)
        self.zero_supply = self.pool_supply == 0
        pooled_population = self.pool_totals(self.p)
        self.base = {k: fraction @ pooled_population for k, fraction in self.entrant.items()}
        self.base_pd = self.incumbent @ pooled_population

    def pool_totals(self, values):
        return np.bincount(self.pool_index, weights=values)

    def build_competition(self):
        clinics = np.array([T.transform(r["lon"], r["lat"]) for r in self.facilities])
        points = np.array([T.transform(r["lon"], r["lat"]) for r in self.rows])
        tree = cKDTree(clinics)
        self.near = {}
        for key, xy in (("clinic", clinics), ("entrant", points)):
            counts = []
            for i, others in enumerate(tree.query_ball_point(xy, 500)):
                if key == "clinic":
                    others = [j for j in others if i != j]
                counts.append((len(others), int(sum(self.staff[j] for j in others))))
            self.near[key] = counts

    def build_hubs(self, model, anchors, keep):
        """Old growth groups remain intact. Novel destinations can earn their own hub.

        Attribution is exclusive even for clinics falling in overlapping old/new footprints.
        No clinic count is inferred from local resident volume or a nearby representative.
        """
        cluster = model.clusters().data
        old_hubs = {g["id"]: g for g in cluster["rows"] if g["mode"] == "growth"}
        owner = dict(cluster["node_map"]["growth"])
        market_groups = {
            row["market_id"]: owner[k] for k, row in zip(self.ids, self.rows) if k in owner
        }
        members = defaultdict(set)
        sites = defaultdict(set)
        for node, gid in owner.items():
            group = model.groups[model.ix[node]]
            market = self.rows_by_node_market(node)
            members[gid].add(self.market_ix[market])
            for site in group["sites"]:
                sites[tuple(model.sites[site])].add(market)
        for ident, row in zip(self.ids, self.rows):
            if ident not in self.points:
                continue
            market = row["market_id"]
            gid = market_groups.setdefault(market, market)
            members[gid].add(self.market_ix[market])
            sites[T.transform(row["lon"], row["lat"])].add(market)
        origins = np.array([T.transform(r["lon"], r["lat"]) for r in self.facilities])
        owners, _ = footprint_owners(np.asarray(list(sites)), list(sites.values()), origins)
        counts = Counter(market_groups[o] for o in owners if o is not None)
        centers, dental, rows, columns, fractions = [], [], [], [], []
        for gid in sorted(members):
            if (gid in old_hubs and old_hubs[gid]["pending"]) or not counts[gid]:
                continue
            indices = np.array(
                [i for i in sorted(members[gid]) if keep[i] and self.s[i] > 0], dtype=int
            )
            if not len(indices):
                continue
            capacity = self.s[indices]
            weights = capacity / capacity.sum()
            rows.extend(indices)
            columns.extend([len(centers)] * len(indices))
            fractions.extend(weights)
            centers.append(np.average(anchors[indices], axis=0, weights=weights))
            dental.append(counts[gid])
        if not centers:
            raise ValueError("expanded model has no destination hubs")
        self.centers = np.asarray(centers)
        self.dental = np.asarray(dental)
        self.internal = sparse.csr_matrix(
            (fractions, (rows, columns)), shape=(len(self.p), len(centers))
        )
        np.testing.assert_allclose(self.internal.sum(axis=0).A1, 1.0, rtol=0, atol=1e-10)

    def rows_by_node_market(self, node):
        # Original destination keys in the published model use the retained market ID.
        if node not in self.market_ix:
            raise ValueError("original market missing")
        return node

    def route(self, regional_km, national_km):
        hr, hn = np.zeros(len(self.centers)), np.zeros(len(self.centers))
        for start in range(0, len(self.mass), 128):
            grid = slice(start, start + 128)
            distances = cdist(self.grid[grid], self.centers) / 1000
            for target, is_regional, scale, exponent in (
                (hr, True, regional_km, 3),
                (hn, False, national_km, 2),
            ):
                probs = choice(distances, attraction(self.dental, is_regional), scale, exponent)
                target += self.mass[grid] @ probs
        np.testing.assert_allclose([hr.sum(), hn.sum()], self.mass.sum(), rtol=0, atol=0.01)
        return self.internal @ hr, self.internal @ hn

    def evaluate(self, params):
        c = config(params)
        with self.lock:
            return self._evaluate(
                c["effect"], c["purpose"], c["national"], c["regionalKm"], c["nationalKm"]
            )

    def response_bytes(self, params, compressed):
        c = config(params)
        with self.lock:
            return self._wire(
                c["effect"],
                c["purpose"],
                c["national"],
                c["regionalKm"],
                c["nationalKm"],
                compressed,
            )

    def _wire(self, effect, purpose, national, regional_km, national_km, compressed):
        result = self._evaluate(effect, purpose, national, regional_km, national_km)
        raw = json.dumps(
            result, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode()
        return gzip.compress(raw, compresslevel=2, mtime=0) if compressed else raw

    def _evaluate(self, effect, purpose, national, regional_km, national_km):
        share = effect * purpose
        demand = self.p.copy()
        if share:
            regional, country = self.route(regional_km, national_km)
            demand = (1 - share) * self.p + share * ((1 - national) * regional + national * country)
        np.testing.assert_allclose(
            demand.sum() + self.outside, self.source_population, rtol=0, atol=0.01
        )
        pooled_demand = self.pool_totals(demand)
        np.testing.assert_allclose(pooled_demand.sum(), demand.sum(), rtol=0, atol=0.01)
        incumbent = self.incumbent @ pooled_demand
        uncaptured = float(pooled_demand[self.zero_supply].sum())
        np.testing.assert_allclose(
            incumbent @ self.staff + uncaptured, demand.sum(), rtol=0, atol=0.01
        )
        scores = {k: f @ pooled_demand for k, f in self.entrant.items()}
        candidate_rows = []
        for i, (ident, row) in enumerate(zip(self.ids, self.rows)):
            valid = not row["pending"]
            previous = self.previous.get(ident, {})
            j = self.market_ix[row["market_id"]]
            group = self.comparison_groups.get(row["market_id"])
            pool = self.pool_index[j]
            candidate_rows.append(
                {
                    "id": ident,
                    "label": row["label"],
                    "province": row["source_region"],
                    "lat": row["lat"],
                    "lon": row["lon"],
                    "supplemental": ident in self.points,
                    "pending": not valid,
                    "one": float(scores[1][i]) if valid else None,
                    "three": float(scores[3][i]) if valid else None,
                    "base_one": float(self.base[1][i]) if valid else None,
                    "base_three": float(self.base[3][i]) if valid else None,
                    "original_one": previous.get("one") if not previous.get("pending") else None,
                    "original_three": previous.get("three")
                    if not previous.get("pending")
                    else None,
                    "nearby_residents": self.points.get(ident, {}).get("nearby_residents"),
                    "market_id": row["market_id"],
                    "market_population": float(demand[j]),
                    "market_dental_count": self.market_dental_counts.get(row["market_id"]),
                    "comparison_group_id": group,
                    "comparison_dental_count": self.comparison_counts.get(group),
                    "comparison_market_count": len(self.comparison_members[group])
                    if group is not None
                    else None,
                    "comparison_population": float(pooled_demand[pool])
                    if group is not None
                    else None,
                    "comparison_effective_dentists": float(self.pool_supply[pool])
                    if group is not None
                    else None,
                    "effective_dentists": float(self.s[j]),
                    "market_change": row.get("market_change", "existing"),
                    "nearby_clinics_500m": self.near["entrant"][i][0],
                    "nearby_doctors_500m": self.near["entrant"][i][1],
                }
            )
        clinic_rows = []
        for i, row in enumerate(self.facilities):
            valid = self.valid[i]
            clinic_rows.append(
                {
                    "id": row["id"],
                    "label": row["name"],
                    "address": row["address"],
                    "code": row["code"],
                    "province": row.get("province") or (row["address"].split() or [""])[0],
                    "lat": row["lat"],
                    "lon": row["lon"],
                    "doctors": int(self.staff[i]),
                    "pending": not bool(valid),
                    "total": float(incumbent[i] * self.staff[i]) if valid else None,
                    "per_doctor": float(incumbent[i]) if valid else None,
                    "base_total": float(self.base_pd[i] * self.staff[i]) if valid else None,
                    "base_per_doctor": float(self.base_pd[i]) if valid else None,
                    "nearby_clinics_500m": self.near["clinic"][i][0],
                    "nearby_doctors_500m": self.near["clinic"][i][1],
                }
            )
        return {
            "release": self.release,
            "parameters": {
                "effect": effect,
                "purpose": purpose,
                "national": national,
                "regionalKm": regional_km,
                "nationalKm": national_km,
            },
            "candidates": candidate_rows,
            "clinics": clinic_rows,
            "distribution": dentist_distribution(incumbent, self.staff, self.valid),
            "meta": {
                "model": "expanded-destination-pooled-v2",
                "hubs": len(self.centers),
                "source_population": self.source_population,
                "active_markets": len(self.comparison_groups),
                "comparison_groups": len(self.comparison_members),
                "market_population": float(demand.sum()),
                "outside_population": self.outside,
                "demand_at_markets_without_incumbent_supply": uncaptured,
                "incumbent_total_resident_equivalent": float(incumbent @ self.staff),
                "zero_staff_institutions": int((self.staff == 0).sum()),
                "definition": "신규 팀 몫은 추가 공급을 포함한 점유율, 기존 기관 몫은 현재 공급의 점유율 × 상권 수요. 소속 의사 균등 가정.",
            },
        }
