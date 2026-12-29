#!/usr/bin/env python3
"""Guard against accidental deletion of real settlements, state and canonical district polygons."""
import sqlite3
import unittest

from stage_india_admin_open_ways import apply_deletions, REMOVE, COUNTS
from stage_uttarakhand_final_names import rows, table


class TestOpenWaysStaging(unittest.TestCase):
    def setUp(self):
        self.before=sqlite3.connect(":memory:")
        self.after=sqlite3.connect(":memory:")
        self.addCleanup(self.before.close)
        self.addCleanup(self.after.close)
        self.before.executescript("""
        CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
        INSERT INTO pack_meta VALUES ('pack_version','4');
        CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,
             sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
        CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
        CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
        INSERT INTO place VALUES
          (1,'Test State','administrative_boundary','4',NULL,NULL,'Test State','IN-HP',0.5,0.5),
          (2,'Fake area','administrative_boundary','5',NULL,NULL,'Test State','IN-HP',0.5,0.5),
          (3,'Real district','administrative_boundary','5',NULL,NULL,'Test State','IN-HP',0.5,0.5),
          (4,'Real village','village',NULL,NULL,'Real district','Test State','IN-HP',0.5,0.5);
        INSERT INTO place_geometry VALUES
          (1,1,'0,0;0,1;1,1;1,0;0,0'),
          (2,2,'0,0;0,1;1,1;1,0;0,0'),
          (3,3,'0,0;0,1;1,1;1,0;0,0'),
          (4,4,'0,0;0,1;1,1;1,0;0,0');
        INSERT INTO place_geometry_rtree VALUES (1,0,1,0,1),(2,0,1,0,1),(3,0,1,0,1),(4,0,1,0,1);
        """)
        self.before.backup(self.after)

    def test_exact_deletion(self):
        self.assertEqual(set(apply_deletions(self.before,self.after,{2:(2,99)},4)),{1,3,4})
        self.assertEqual(rows(self.after),{k:v for k,v in rows(self.before).items() if k!=2})
        self.assertEqual(table(self.after,"place_geometry"),[r for r in table(self.before,"place_geometry") if r[0]!=2])
        self.assertEqual(table(self.after,"place_geometry_rtree"),[r for r in table(self.before,"place_geometry_rtree") if r[0]!=2])
        self.assertEqual(dict(table(self.after,"pack_meta"))["pack_version"],"5")

    def test_reject_state_or_settlement(self):
        for i in (1,4):
            with self.assertRaises(ValueError):
                apply_deletions(self.before,self.after,{i:(i,99)},4)
            self.assertEqual(rows(self.before),rows(self.after))
            self.assertEqual(table(self.before,"place_geometry"),table(self.after,"place_geometry"))

    def test_reject_unexpected_owner(self):
        with self.assertRaises(ValueError):
            apply_deletions(self.before,self.after,{2:(3,99)},4)
        self.assertEqual(rows(self.before),rows(self.after))

    def test_scope(self):
        self.assertEqual(len(REMOVE),10)
        self.assertEqual(sum(map(len,REMOVE.values())),45)
        self.assertEqual(sum(v[0] for v in COUNTS.values()),28)


if __name__=="__main__":
    unittest.main()
