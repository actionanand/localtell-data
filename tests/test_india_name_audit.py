import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from audit_india_names import classify, run


class IndiaNameAuditTests(unittest.TestCase):
    def test_script_classification(self):
        self.assertIsNone(classify("Nagercoil"))
        self.assertIsNone(classify("São Tomé"))
        self.assertEqual("native-only", classify("நாகர்கோவில்")["kind"])
        self.assertEqual("mixed-script", classify("நாகர்கோவில் (Nagercoil)")["kind"])
        self.assertEqual(["TAMIL"], classify("நாகர்கோவில்")["scripts"])
        self.assertEqual("native-only", classify("दिल्ली")["kind"])

    def test_read_only_audit_and_checksum_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inp = root / "release"
            inp.mkdir()
            db = root / "fixture.db"
            with sqlite3.connect(db) as conn:
                conn.executescript("""
                    CREATE TABLE pack_meta (key TEXT PRIMARY KEY, value TEXT);
                    INSERT INTO pack_meta VALUES ('schema_version','3'),('pack_id','TN'),('pack_version','3');
                    CREATE TABLE place (id INTEGER PRIMARY KEY, name TEXT, place_type TEXT, admin_level TEXT,
                    sub_district TEXT, district TEXT, state TEXT, state_code TEXT, latitude REAL, longitude REAL);
                """)
                conn.executemany("INSERT INTO place VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
                    (1,"நாகர்கோவில்","town",None,None,"Kanyakumari","Tamil Nadu","IN-TN",8.18,77.43),
                    (2,"Chennai","city",None,None,"சென்னை","Tamil Nadu","IN-TN",13.08,80.27),
                    (3,"Madurai","city",None,None,"Madurai","Tamil Nadu","IN-TN",9.92,78.12),
                ])
            archive = inp / "TN.db.gz"
            archive.write_bytes(gzip.compress(db.read_bytes()))
            entry = {"id":"TN","version":3,"compressedBytes":archive.stat().st_size,
                     "uncompressedBytes":db.stat().st_size,"sha256":hashlib.sha256(archive.read_bytes()).hexdigest()}
            manifest = inp / "manifest.json"
            manifest.write_text(json.dumps({"schemaVersion":2,"packs":[entry]}))
            cfg = {"packs":[{"id":"TN","enabled":True,"region":"south","displayOrder":1}]}
            summary = run(inp, root / "reports", cfg)
            self.assertEqual(3, summary["records"])
            self.assertEqual(2, summary["affectedRecords"])
            self.assertEqual({"name":1,"district":1}, summary["affectedFields"])
            report = (root / "reports/naming-review-IN-TN.jsonl").read_text()
            self.assertIn("நாகர்கோவில்", report)
            self.assertEqual(entry["sha256"], hashlib.sha256(archive.read_bytes()).hexdigest())
            manifest.write_text(json.dumps({"schemaVersion":2,"packs":[{**entry,"sha256":"0"*64}]}))
            with self.assertRaises(ValueError):
                run(inp, root / "bad", cfg)
            self.assertFalse((root / "bad").exists())


if __name__ == "__main__":
    unittest.main()
