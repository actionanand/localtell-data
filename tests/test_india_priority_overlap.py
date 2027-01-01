"""Synthetic guard regression cases; the real Pakistan audit is documented separately."""
import gzip
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shapely.geometry import box, mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/countries"))
import check_india_priority_overlap as guard


def ring(x0, y0, x1, y1):
    return ";".join(f"{y},{x}" for x, y in box(x0, y0, x1, y1).exterior.coords)


class IndiaGuardTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.reference = self.root / "reference.geojson.gz"
        with gzip.open(self.reference, "wt", encoding="utf-8") as f:
            json.dump({"type": "Feature", "properties": {"role": guard.REFERENCE_ROLE},
                       "geometry": mapping(box(70, 20, 71, 21))}, f)
        self.pin = patch.object(guard, "REFERENCE_SHA256", guard.sha256(self.reference))
        self.pin.start()
        self.addCleanup(self.pin.stop)
        self.asset = self.root / "PK-X.db.gz"
        self.manifest = self.root / "manifest-PK.json"

    def build(self, region, points=(), extras=()):
        path = self.root / "pack.db"
        with sqlite3.connect(path) as db:
            db.executescript("""
            CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
            CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,
                               admin_level TEXT,latitude REAL,longitude REAL);
            CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER,
                 geometry TEXT,FOREIGN KEY(place_id) REFERENCES place(id));
            """)
            db.executemany("INSERT INTO pack_meta VALUES (?,?)",
                           [("schema_version", "3"),("pack_id","PK-X"),("country_code","PK")])
            db.execute("INSERT INTO place VALUES (1,'Region','administrative_boundary','4',20.5,69.5)")
            db.execute("INSERT INTO place_geometry VALUES (1,1,?)", (region,))
            for i, (lat, lon) in enumerate(points, 2):
                db.execute("INSERT INTO place VALUES (?,?,'village',NULL,?,?)",
                           (i, f"Point {i}", lat, lon))
            for i, value in enumerate(extras, 2):
                db.execute("INSERT INTO place_geometry VALUES (?,1,?)", (i, value))
            db.commit()
        with gzip.open(self.asset, "wb") as dest:
            dest.write(path.read_bytes())
        self.manifest.write_text(json.dumps({"schemaVersion":1,"countryCode":"PK",
            "packs":[{"id":"PK-X","sha256":guard.sha256(self.asset),
                      "compressedBytes":self.asset.stat().st_size,
                      "uncompressedBytes":path.stat().st_size}]}))
        path.unlink()

    def check(self):
        report = {}
        guard.verify_release(self.manifest, self.root, self.reference, report)
        return report

    def test_disjoint_passes(self):
        self.build(ring(68,20,69.9,21), [(20.2,69.1)])
        self.assertTrue(self.check()["passed"])

    def test_boundary_only_contact_passes(self):
        self.build(ring(69,20,70,21))
        p = self.check()["packs"][0]
        self.assertTrue(p["passed"])
        self.assertEqual(p["boundaryOnlyTouches"], 1)

    def test_region_overlaps_even_if_representative_outside(self):
        self.build(ring(69,20,70.2,21))
        p = self.check()["packs"][0]
        self.assertFalse(p["passed"])
        self.assertEqual(p["ringsWithPositiveAreaOverlap"], 1)
        self.assertEqual(p["pointsWithinOrOnIndia"], 0)

    def test_point_strictly_inside_rejected(self):
        self.build(ring(69,20,69.9,21), [(20.5,70.5)])
        self.assertEqual(self.check()["packs"][0]["pointsWithinOrOnIndia"], 1)

    def test_point_on_boundary_rejected(self):
        self.build(ring(69,20,70,21), [(20.5,70)])
        self.assertFalse(self.check()["passed"])

    def test_non_region_ring_overlap_rejected(self):
        self.build(ring(69,20,69.9,21), extras=[ring(70.1,20.1,70.2,20.2)])
        self.assertFalse(self.check()["passed"])

    def test_malformed_ring_rejected(self):
        self.build(ring(69,20,69.9,21), extras=["20,69;21,69;21,70"])
        self.assertFalse(self.check()["passed"])

    def test_invalid_point_rejected(self):
        self.build(ring(69,20,69.9,21), [(95,69)])
        self.assertFalse(self.check()["passed"])

    def test_tampered_archive_rejected(self):
        self.build(ring(69,20,69.9,21))
        with self.asset.open("ab") as f:
            f.write(b"tamper")
        self.assertFalse(self.check()["passed"])

    def test_missing_archive_rejected(self):
        self.build(ring(69,20,69.9,21))
        self.asset.unlink()
        with self.assertRaisesRegex(ValueError, "inventory mismatch"):
            self.check()

    def test_extra_archive_rejected(self):
        self.build(ring(69,20,69.9,21))
        (self.root / "PK-BAD.db.gz").touch()
        with self.assertRaisesRegex(ValueError, "inventory mismatch"):
            self.check()

    def test_wrong_reference_rejected(self):
        self.build(ring(69,20,69.9,21))
        with self.reference.open("ab") as f:
            f.write(b"tamper")
        with self.assertRaisesRegex(ValueError, "reference checksum mismatch"):
            self.check()

    def test_india_manifest_rejected(self):
        self.build(ring(69,20,69.9,21))
        data = json.loads(self.manifest.read_text())
        data["countryCode"] = "IN"
        self.manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "non-India"):
            self.check()

    def test_antimeridian_rejected(self):
        with self.assertRaisesRegex(ValueError, "Antimeridian"):
            guard.decode_ring("0,179;0,-179;1,-179;1,179;0,179")


if __name__ == "__main__":
    unittest.main()
