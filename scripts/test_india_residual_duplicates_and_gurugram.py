#!/usr/bin/env python3
"""Deletion safeguards and full precision preview serialization."""
import sqlite3
import unittest
from stage_india_residual_duplicates_and_gurugram import apply, duplicate_plan
from stage_uttarakhand_final_names import rows, table, winning_id
from review_india_residual_state_replacement import encode_preview_ring
from test_locality_lookup import parse_ring

class RemovalTests(unittest.TestCase):
    def setUp(self):
        self.a=sqlite3.connect(":memory:")
        self.b=sqlite3.connect(":memory:")
        self.addCleanup(self.a.close)
        self.addCleanup(self.b.close)
        self.a.executescript("""
        CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
        INSERT INTO pack_meta VALUES ('pack_version','4');
        CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,
            sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
        CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
        CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
        INSERT INTO place VALUES
          (1,'State','administrative_boundary','4',NULL,NULL,'State','IN-TN',0.5,0.5),
          (2,'Village','village',NULL,'Taluk','District','State','IN-TN',0.5,0.5),
          (3,'Village','village',NULL,'Taluk','District','State','IN-TN',0.5,0.5),
          (4,'Distinct village','village',NULL,'Taluk','District','State','IN-TN',0.5,0.5);
        INSERT INTO place_geometry VALUES
          (1,1,'0,0;0,1;1,1;1,0;0,0'),
          (2,2,'0,0;0,1;1,1;1,0;0,0'),
          (3,3,'0,0;0,1;1,1;1,0;0,0'),
          (4,4,'0,0;0,1;1,1;1,0;0,0');
        INSERT INTO place_geometry_rtree VALUES (1,0,1,0,1),(2,0,1,0,1),(3,0,1,0,1),(4,0,1,0,1);
        """)
        self.a.backup(self.b)

    def test_identical_only(self):
        apply(self.a,self.b,{3:[3]},{3:2},4,5)
        self.assertEqual(set(rows(self.b)),{1,2,4})
        for y,x in ((0.5,0.5),(0.01,0.99),(9.,9.)):
            self.assertEqual(winning_id(self.a,y,x),winning_id(self.b,y,x))

    def test_distinct_or_uncorroborated_never_removed(self):
        for removal,retained in (({4:[4]},{4:2}),({3:[3]},{}),({1:[1]},{}),
                                ({2:[2]},{2:3}),({1:[1]},{1:2})):
            with self.assertRaises(ValueError):
                apply(self.a,self.b,removal,retained,4,5)
        self.assertEqual(rows(self.a),rows(self.b))

    def test_different_geometry_never_removed(self):
        for db in (self.a,self.b):
            db.execute("UPDATE place_geometry SET geometry='0,0;0,1;1,1;0,0' WHERE id=3")
            db.commit()
        with self.assertRaises(ValueError):
            apply(self.a,self.b,{3:[3]},{3:2},4,5)
        self.assertEqual(table(self.a,"place_geometry"),table(self.b,"place_geometry"))

    def test_different_rtree_never_removed(self):
        for db in (self.a,self.b):
            db.execute("UPDATE place_geometry_rtree SET max_lng=0.9 WHERE id=3")
            db.commit()
        with self.assertRaises(ValueError):
            apply(self.a,self.b,{3:[3]},{3:2},4,5)
        self.assertEqual(rows(self.a),rows(self.b))

class PrecisionTests(unittest.TestCase):
    def test_double_roundtrip(self):
        ring=[(11.123456789012345,78.12345678901234),(12.123456789012345,78.12345678901234),
              (11.987654321123456,79.00000000000001),(11.123456789012345,78.12345678901234)]
        self.assertEqual(parse_ring(encode_preview_ring(ring,True)),ring)
        self.assertNotEqual(parse_ring(encode_preview_ring(ring)),ring)

if __name__=="__main__": unittest.main()
