"""Rebuild the portable site comparison and the README graphic from one fixture."""

import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools/location_explorer"))
from entry_scenarios import EntryScenarios
from server import decay

# One drawing unit is eight meters. No geographic coordinates or real addresses.
SITES = [(161, 191), (384, 346), (626, 144)]
CLINICS = [
    (92, 120, 1),
    (255, 224, 2),
    (221, 380, 1),
    (366, 145, 3),
    (435, 413, 1),
    (512, 315, 2),
    (694, 97, 1),
    (575, 228, 2),
    (683, 382, 1),
]
BASE = 48000
GROWTH = 6000


def river(x):
    return 330 - x * 0.16 + 50 * math.sin(x / 95 + 1)


def distribute(mass, total):
    exact = np.array(mass) * total / sum(mass)
    counts = np.floor(exact).astype(int)
    order = np.argsort(counts - exact, kind="stable")
    counts[order[: total - counts.sum()]] += 1
    return counts


def town():
    rng = random.Random(405)
    # Gaussian neighborhoods on both banks of an illustrative river.
    districts = [
        (165, 175, 90, 81, 1.1),
        (405, 340, 116, 82, 1.3),
        (357, 120, 78, 66, 1),
        (620, 160, 100, 84, 1),
        (640, 398, 67, 72, 0.53),
        (160, 408, 62, 50, 0.52),
    ]
    xy, mass, housing = [], [], []
    for j in range(19, 485, 14):
        for i in range(18, 788, 14):
            x, y = i + rng.randint(-5, 5), j + rng.randint(-5, 5)
            if abs(y - river(x)) < 19:
                continue
            density = sum(
                a * math.exp(-0.5 * (((x - u) / w) ** 2 + ((y - v) / h) ** 2))
                for u, v, w, h, a in districts
            )
            if density < 0.18 or rng.random() > min(1, 1.45 * density):
                continue
            xy.append((x, y))
            mass.append(density * rng.uniform(0.3, 1.7))
            housing.append(math.exp(-0.5 * (((x - 651) / 47) ** 2 + ((y - 166) / 39) ** 2)))
    return xy, distribute(mass, BASE), distribute(housing, GROWTH)


def scenarios():
    xy, residents, addition = town()
    positions = [(x, y) for x, y, _ in CLINICS] + SITES
    proximity = decay(8 * cdist(positions, xy))
    anchors = SITES + [(372, 125), (645, 379), (159, 407)]
    appeal = decay(8 * cdist(xy, anchors)) * [5, 7, 5, 6, 3, 3]
    # Unit weight for the outside option. Six pre-grouped markets.
    allocation = appeal / (1 + appeal.sum(axis=1, keepdims=True))
    model = EntryScenarios(
        proximity,
        residents,
        allocation,
        [n for x, y, n in CLINICS],
        [0.12, 0.30, 0.15, 0.27, 0.09, 0.07],
    )
    cases = []
    for population in [residents, residents + addition]:
        for team in (1, 2, 3):
            scores = model.evaluate(team, population)
            cases.append(
                [
                    {
                        "score": round(b, 6),
                        "pooled": round(p, 6),
                        "direct": round(d, 6),
                        "destination": round(w, 6),
                        "nearby": int(population[proximity[i] >= decay(1000)].sum()),
                    }
                    for i, (b, p, d, w) in enumerate(
                        zip(scores.blend, scores.pooled, scores.direct, scores.destination),
                        start=len(CLINICS),
                    )
                ]
            )
    return {
        "sites": SITES,
        "clinics": CLINICS,
        "cases": cases,
        "base": BASE,
        "growth": GROWTH,
        "cells": [[x, y, int(n), int(g)] for (x, y), n, g in zip(xy, residents, addition)],
    }


def artifacts():
    from atlas import cover, terrain

    data = scenarios()
    land = terrain(river)
    yield ROOT / "docs/images/cover.svg", cover(data, land)
    template = (HERE / "index.template.html").read_text(encoding="utf-8")
    if template.count("/*DATA*/ null") != 1 or template.count("<!--TERRAIN-->") != 1:
        raise ValueError("missing or ambiguous demo template markers")
    yield (
        ROOT / "docs/site-lab.html",
        template.replace("<!--TERRAIN-->", land).replace(
            "/*DATA*/ null", json.dumps(data, separators=(",", ":"), allow_nan=False)
        ),
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the checked-in demo")
    options = parser.parse_args()
    for path, result in artifacts():
        if options.check:
            if path.read_text(encoding="utf-8") != result:
                raise SystemExit(f"Rebuild {path.name} with python tools/site_lab/build.py")
        else:
            path.write_text(result, encoding="utf-8")
        print(path.relative_to(ROOT))
