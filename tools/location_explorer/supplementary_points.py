"""Serve the nationwide secondary sites that fall inside the requested map viewport."""

import hashlib
import json
import math
from bisect import bisect_left, bisect_right
from functools import lru_cache


@lru_cache(maxsize=2)
def _point_index(path, sha256, release_id, expected_count):
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != sha256:
        raise ValueError("invalid supplemental-site digest")
    release = json.loads(payload)
    if (
        release["schema_version"] != 1
        or release["release_id"] != release_id
        or len(release["points"]) != expected_count
    ):
        raise ValueError("unknown supplemental-site schema")
    points = sorted(release["points"], key=lambda point: point["lon"])
    return [point["lon"] for point in points], points


def _release(root):
    pointer = json.loads((root / "latest.json").read_text())
    release_id = pointer["release_id"]
    if (
        pointer["schema_version"] != 1
        or not release_id.isalnum()
        or pointer["release_path"] != f"releases/{release_id}/points.json"
    ):
        raise ValueError("invalid supplemental-site release")
    longitudes, points = _point_index(
        root / pointer["release_path"], pointer["sha256"], release_id, pointer["points"]
    )
    return release_id, longitudes, points


def search_points(root, query):
    normalized = "".join(query.split()).casefold()
    if not 2 <= len(normalized) <= 100:
        raise ValueError("invalid address query")
    release_id, _, points = _release(root)
    matches = sorted(
        (p for p in points if normalized in "".join(p["label"].split()).casefold()),
        key=lambda p: (p["label"], p["id"]),
    )
    fields = ("id", "label", "lon", "lat")
    return {
        "release_id": release_id,
        "count": len(matches),
        "points": [{key: p[key] for key in fields} for p in matches[:30]],
    }


def map_points(root, bounds):
    west, south, east, north = map(float, bounds.split(","))
    if not (
        all(map(math.isfinite, (west, south, east, north)))
        and -180 <= west < east <= 180
        and -90 <= south < north <= 90
    ):
        raise ValueError("invalid map bounds")
    release_id, longitudes, points = _release(root)
    start, stop = bisect_left(longitudes, west), bisect_right(longitudes, east)
    visible = [p for p in points[start:stop] if south <= p["lat"] <= north]
    fields = (
        "id",
        "label",
        "lon",
        "lat",
        "stores",
        "daily",
        "low_floor",
        "purposes",
        "nearby_residents",
    )
    markers = (
        [{key: point[key] for key in fields} for point in visible] if len(visible) <= 1500 else []
    )
    return {"release_id": release_id, "count": len(visible), "points": markers}
