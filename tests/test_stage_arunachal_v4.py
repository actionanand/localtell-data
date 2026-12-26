import json
from pathlib import Path
import sqlite3
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from stage_arunachal_v4 import apply_placeholders, PLACEHOLDER
from audit_india_names import COLUMNS


class ArunachalV4Tests(unittest.TestCase):
    def setUp(self):
        self.before = sqlite3.connect(":memory:")
        self.after = sqlite3.connect(":memory:")
        self.addCleanup(self.before.close)
        self.addCleanup(self.after.close)
        self.before.executescript("""
          CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
          INSERT INTO pack_meta VALUES ('pack_version','3'),('schema_version','3'),('pack_id','AR');
          CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,
              sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
          CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER,geometry TEXT);
          CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
          INSERT INTO place_geometry VALUES (1,1,'28,95;28,96;29,96;29,95;28,95');
          INSERT INTO place_geometry_rtree VALUES(1,28,29,95,96);
        """)
        row = lambda i,n: (i,n,"village",None,"Mipi Circle","Dibang Valley","Arunachal Pradesh","IN-AR",28.5,95.5)
        self.before.executemany("INSERT INTO place VALUES (?,?,?,?,?,?,?,?,?,?)",[
            row(1,"未核实"),row(2,"Verified"),row(3,"Approximate nearby: Example")])
        self.before.commit()
        self.before.backup(self.after)
        pending = dict(zip(COLUMNS,row(1,"未核实")),reviewCategory="pending_bhuvan")
        approx = dict(zip(COLUMNS,row(3,"原名")),reviewCategory="approximate_exact_identity_pending",
                      currentDisplayName="Approximate nearby: Example")
        self.ledger = {"packId":"AR","sourceVersion":3,"sourceSha256":"example","reviewOnly":True,
                       "records":[pending,approx]}
        self.review = {"sourceSha256":"example","approximateNames":[{"id":3}]}

    def test_retains_geometry_and_names(self):
        self.assertEqual(apply_placeholders(self.before,self.after,self.ledger,self.review),{1:PLACEHOLDER})
        self.assertEqual(self.after.execute("SELECT id,name FROM place ORDER BY id").fetchall(),
                         [(1,PLACEHOLDER),(2,"Verified"),(3,"Approximate nearby: Example")])
        self.assertEqual(self.after.execute("SELECT * FROM place_geometry").fetchall(),
                         self.before.execute("SELECT * FROM place_geometry").fetchall())
        self.assertEqual(self.after.execute("SELECT value FROM pack_meta WHERE key='pack_version'").fetchone(),("4",))

    def test_reject_missing_and_duplicate_ledger_records(self):
        for records in ([self.ledger["records"][1]], self.ledger["records"] + self.ledger["records"][:1]):
            with self.subTest(records=records), self.assertRaises(ValueError):
                apply_placeholders(self.before,self.after,dict(self.ledger,records=records),self.review)
        self.assertEqual(self.after.execute("SELECT name FROM place WHERE id=1").fetchone(),("未核实",))

    def test_reject_coordinate_mismatch(self):
        self.ledger["records"][0]["latitude"] = 29.0
        with self.assertRaisesRegex(ValueError,"identity mismatch"):
            apply_placeholders(self.before,self.after,self.ledger,self.review)
