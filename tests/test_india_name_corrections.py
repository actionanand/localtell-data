import gzip
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from apply_india_name_corrections import run
from audit_india_names import COLUMNS
from state_tools import sha256


class IndiaCorrectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.release = self.root / "release"
        self.release.mkdir()
        self.db = self.root / "baseline.db"
        self.rows = [
            (1, "தமிழ்", "village", None, "Taluk", "District", "Tamil Nadu", "IN-TN", 10.5, 77.5),
            (2, "English", "town", None, "Taluk", "District", "Tamil Nadu", "IN-TN", 10.6, 77.6),
            (3, "தமிழ் (Tamil)", "village", None, "Taluk", "District", "Tamil Nadu", "IN-TN", 10.7, 77.7),
            (4, "Tamil Nadu", "administrative_boundary", "4", None, None, "Tamil Nadu", "IN-TN", 10.5, 77.5),
        ]
        with sqlite3.connect(self.db) as conn:
            conn.executescript("""
            CREATE TABLE pack_meta (key TEXT PRIMARY KEY, value TEXT);
            INSERT INTO pack_meta VALUES ('schema_version','3'),('pack_id','TN'),('pack_version','3'),('pack_name','Tamil Nadu');
            CREATE TABLE place (id INTEGER PRIMARY KEY, name TEXT, place_type TEXT, admin_level TEXT,
              sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
            CREATE TABLE place_geometry (id INTEGER PRIMARY KEY, place_id INTEGER, geometry TEXT);
            CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
            INSERT INTO place_geometry VALUES (1,4,'10,77;10,78;11,78;11,77;10,77'),(2,1,'10.4,77.4;10.4,77.6;10.6,77.6;10.6,77.4;10.4,77.4');
            INSERT INTO place_geometry_rtree VALUES (1,10,11,77,78),(2,10.4,10.6,77.4,77.6);
            """)
            conn.executemany("INSERT INTO place VALUES (?,?,?,?,?,?,?,?,?,?)", self.rows)
        self.archive = self.release / "TN.db.gz"
        self.archive.write_bytes(gzip.compress(self.db.read_bytes()))
        self.entry = {"id": "TN","version":3,"sha256":sha256(self.archive),"compressedBytes":self.archive.stat().st_size,"uncompressedBytes":self.db.stat().st_size}
        self.other = {"id":"KL","version":3,"sha256":"other"}
        self.manifest = self.release / "manifest.json"
        self.manifest.write_text(json.dumps({"schemaVersion":2,"packs":[self.entry,self.other]}))
        self.mapping = {"packId":"TN","sourceVersion":3,"sourceSha256":sha256(self.archive),"sourceManifestSha256":sha256(self.manifest),"expectedRecords":4,
                        "changes":[{"original":dict(zip(COLUMNS,self.rows[0])),"romanized":"Tamil","source":{"method":"osm-tag","osmType":"way","osmId":123,"nameTag":"name:en","names":{"name":"தமிழ்","name:en":"Tamil"}}}]}
        self.map_path = self.root / "mapping.json"

    def apply(self):
        self.map_path.write_text(json.dumps(self.mapping))
        return run(self.release,self.map_path,self.root/"output")

    def test_only_approved_name_and_version_change(self):
        result = self.apply()
        self.assertEqual(result["changedRecords"],1)
        self.assertEqual(result["unchangedRecords"],3)
        self.assertEqual(sha256(self.archive), self.entry["sha256"])
        with sqlite3.connect(self.root/"output/TN.db") as conn:
            self.assertEqual(conn.execute("SELECT name FROM place ORDER BY id").fetchall(),
                             [("தமிழ் (Tamil)",),("English",),("தமிழ் (Tamil)",),("Tamil Nadu",)])
            self.assertEqual(conn.execute("SELECT value FROM pack_meta WHERE key='pack_version'").fetchone(),("4",))
        manifest = json.loads((self.root/"output/manifest.json").read_text())
        self.assertEqual(manifest["packs"][1],self.other)
        self.assertEqual(manifest["packs"][0]["version"],4)
        output = subprocess.check_output([sys.executable, str(ROOT/"scripts/check_india_name_lookup.py"),
                                          "--release-dir",str(self.release),"--mapping",str(self.map_path),
                                          "--candidate-dir",str(self.root/"output")],text=True)
        self.assertIn("PASS 13/13 coordinate regressions",output)

    def test_reject_english_and_mixed(self):
        for row in self.rows[1:3]:
            self.mapping["changes"][0]["original"] = dict(zip(COLUMNS,row))
            with self.assertRaisesRegex(ValueError,"protected"):
                self.apply()
            self.assertFalse((self.root/"output").exists())

    def test_reject_stale_coordinates(self):
        self.mapping["changes"][0]["original"]["latitude"] = 0
        with self.assertRaisesRegex(ValueError,"no longer matches"):
            self.apply()
        self.assertFalse((self.root/"output").exists())

    def test_reject_changed_source_archive(self):
        self.archive.write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError,"archive mismatch"):
            self.apply()

    def test_source_supported_romanization_requires_evidence(self):
        evidence = self.mapping["changes"][0]["source"]
        evidence["method"] = "source-supported-romanization"
        evidence["nameTag"] = None
        with self.assertRaisesRegex(ValueError, "Missing romanization references"):
            self.apply()
        evidence["referenceUrls"] = ["https://example.org/reference"]
        with self.assertRaisesRegex(ValueError, "Missing romanization review notes"):
            self.apply()
        evidence["notes"] = "Synthetic reference for test only"
        result = self.apply()
        self.assertEqual(result["changedRecords"], 1)

    def test_reject_unverified_source_tag(self):
        self.mapping["changes"][0]["romanized"] = "Different"
        with self.assertRaisesRegex(ValueError,"Source tag mismatch"):
            self.apply()


if __name__ == "__main__":
    unittest.main()
