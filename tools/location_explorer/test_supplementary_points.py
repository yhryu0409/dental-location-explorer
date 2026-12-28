"""Public viewport, search and integrity checks on a fictional release."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from supplementary_points import map_points, search_points


class SupplementaryPointsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "releases/demo/points.json"
        self.path.parent.mkdir(parents=True)
        self.common = {
            "daily": 4,
            "low_floor": 2,
            "stores": 7,
            "purposes": ["grocery"],
            "nearby_residents": 1000,
            "internal": "omitted",
        }
        self.points = [
            dict(self.common, id=f"p{i}", label=f"Hill Road {i}", lon=x, lat=y)
            for i, (x, y) in enumerate([(3, 4), (1, 2), (1, 1), (4, 4)])
        ]
        self.publish(self.points)

    def publish(self, points):
        payload = json.dumps({"schema_version": 1, "release_id": "demo", "points": points}).encode()
        self.path.write_bytes(payload)
        pointer = {
            "schema_version": 1,
            "release_id": "demo",
            "points": len(points),
            "release_path": "releases/demo/points.json",
            "sha256": hashlib.sha256(payload).hexdigest(),
        }
        (self.root / "latest.json").write_text(json.dumps(pointer))

    def test_viewport_includes_boundaries_and_filters_fields(self):
        result = map_points(self.root, "1,2,3,4")
        self.assertEqual([r["id"] for r in result["points"]], ["p1", "p0"])
        self.assertNotIn("internal", result["points"][0])
        for bounds in ["nan,2,3,4", "1,2,0,4", "1,2,3,95", "1,2,3"]:
            with self.assertRaises(ValueError):
                map_points(self.root, bounds)

    def test_large_viewport_and_search_limits(self):
        self.publish(
            [
                dict(self.common, id=str(i), label=f"Hill Road {i}", lon=2, lat=3)
                for i in range(1501)
            ]
        )
        self.assertEqual(
            map_points(self.root, "1,2,3,4"), {"release_id": "demo", "points": [], "count": 1501}
        )
        result = search_points(self.root, " HILLro ad ")
        self.assertEqual(result["count"], 1501)
        self.assertEqual(len(result["points"]), 30)
        self.assertEqual(set(result["points"][0]), {"id", "label", "lon", "lat"})
        with self.assertRaises(ValueError):
            search_points(self.root, " ")

    def test_reject_unverified_payload(self):
        self.path.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "digest"):
            search_points(self.root, "hill")
