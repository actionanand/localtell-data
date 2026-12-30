"""Read-only review must detect rather than silently repair overlap or drift."""
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/countries"))
from audit_bangladesh_boundaries import audit, polygons


def ring(x1, y1, x2, y2):
    return [(y1, x1), (y1, x2), (y2, x2), (y2, x1), (y1, x1)]


def fixture():
    divisions, districts, features = {}, {}, []
    for i, letter in enumerate("ABCDEFGH"):
        code = f"BD-{letter}"
        divisions[code] = {"osmId": i + 1, "name": code}
        features.append({"osm_type": "relation", "osm_id": i + 1, "iso": code,
                         "name": code, "admin_level": "4", "place_type": "administrative_boundary",
                         "rings": [ring(i, 0, i + 1, 1)]})
        for j in range(8):
            n = i * 8 + j + 1
            child = f"BD-{n:02}"
            districts[child] = {"osmId": n + 100, "name": child, "division": code}
            features.append({"osm_type": "relation", "osm_id": n + 100, "iso": child,
                             "name": child, "admin_level": "5", "place_type": "administrative_boundary",
                             "rings": [ring(i, j / 8, i + 1, (j + 1) / 8)]})
    return features, {"divisions": divisions, "districts": districts}


@unittest.skipUnless(importlib.util.find_spec("shapely"), "optional geometry dependency")
class BangladeshBoundaryAuditTests(unittest.TestCase):
    def test_detect_overlap_without_modifying_source(self):
        features, ids = fixture()
        # A India extent overlaps a strip in A; touching B is not positive-area overlap.
        india = {"TEST": polygons([ring(0.9, 0, 1, 1)], "TEST")}
        features += [
            {"osm_type": "node", "osm_id": 1000, "name": "Native label",
             "place_type": "village", "point": [0.05, 0.95], "name_source": "unresolved"},
            {"osm_type": "node", "osm_id": 1001, "name": "Boundary point",
             "place_type": "locality", "point": [0.05, 1.0], "name_source": "name"},
            {"osm_type": "node", "osm_id": 1002, "name": "Outside point",
             "place_type": "village", "point": [2, 0.5], "name_source": "name"},
        ]
        report = audit(features, ids, india)
        self.assertEqual([], report["divisionOverlap"])
        self.assertEqual([], report["districtOverlap"])
        self.assertEqual([], report["districtOutsideParent"])
        self.assertTrue(all(row["uncoveredKm2"] == 0 for row in report["districtGaps"]))
        self.assertEqual("BD-A", report["indiaOverlap"][0]["division"])
        self.assertEqual("node:1000", report["indiaOverlapPoints"][0]["identity"])
        self.assertEqual("BD-01", report["unresolvedNames"][0]["districts"][0])
        self.assertEqual(["BD-A", "BD-B"], report["ambiguousDivisionPoints"][0]["divisions"])
        self.assertEqual("node:1002", report["outsideDivisionPoints"][0]["identity"])
        self.assertEqual("Native label", features[-3]["name"])

    def test_detect_district_outside_parent_and_cross_district_overlap(self):
        features, ids = fixture()
        features[1]["rings"] = [ring(0, 0, 1.1, 0.125)]
        report = audit(features, ids, {})
        self.assertEqual("BD-01", report["districtOutsideParent"][0]["district"])
        self.assertTrue(any(row["first"] == "BD-01" and row["second"] == "BD-09"
                            for row in report["districtOverlap"]))

    def test_polygon_crosses_india_even_when_point_is_safe(self):
        features, ids = fixture()
        india = {"TEST": polygons([ring(0.9, 0, 1, 1)], "TEST")}
        features.append({"osm_type": "way", "osm_id": 1001, "name": "Cross-border way",
                         "place_type": "village", "point": [0.1, 0.85], "name_source": "name",
                         "rings": [ring(0.8, 0.05, 0.95, 0.15)]})
        report = audit(features, ids, india)
        self.assertEqual([], report["indiaOverlapPoints"])
        self.assertEqual("way:1001", report["settlementGeometryIndiaOverlap"][0]["identity"])

    def test_invalid_polygon_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "invalid ring"):
            polygons([[(0, 0), (1, 1), (0, 1), (1, 0), (0, 0)]], "test")

    def test_source_identity_drift_is_rejected(self):
        features, ids = fixture()
        features[0]["name"] = "Changed"
        with self.assertRaisesRegex(ValueError, "identity drift"):
            audit(features, ids, {})

    def test_missing_district_is_rejected(self):
        features, ids = fixture()
        del ids["districts"]["BD-64"]
        with self.assertRaisesRegex(ValueError, "64 district codes"):
            audit(features, ids, {})


if __name__ == "__main__":
    unittest.main()
