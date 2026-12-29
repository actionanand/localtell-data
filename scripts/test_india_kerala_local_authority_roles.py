#!/usr/bin/env python3
"""Role-only scope, coverage guards, logical diff and synthetic lookup regression."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
try:
    from shapely.geometry import box
except ImportError:
    box=None
from stage_india_kerala_local_authority_roles import (
    PARENTS, WARD_IDS, parent_and_ward, fraction_inside, verify_logical, stage)
from stage_uttarakhand_final_names import rows
from state_tools import sha256,gzip_deterministic

class RoleTests(unittest.TestCase):
    def test_role_scope(self):
        self.assertEqual(len(WARD_IDS),41)
        self.assertEqual(parent_and_ward(9364,{"name":PARENTS[9364][0],"admin_level":"5"}),(9364,None,"8"))
        self.assertEqual(parent_and_ward(9398,{"name":"Ward 01, Chelakkadavu","admin_level":"6"}),(9379,1,"10"))
        self.assertEqual(parent_and_ward(9356,{"name":"Ward 10","admin_level":"6"}),(9364,10,"10"))
        for i,r in [(9999,{"name":"Ward 1","admin_level":"6"}),
                    (9357,{"name":"Ward 16, Unrelated","admin_level":"6"}),
                    (9398,{"name":"Ward 21, Other","admin_level":"6"}),
                    (9364,{"name":"Malappuram","admin_level":"5"})]:
            with self.assertRaises(ValueError):parent_and_ward(i,r)
    @unittest.skipIf(box is None,"Shapely not installed in test environment")
    def test_coverage_fraction(self):
        self.assertEqual(fraction_inside(box(0,0,1,1),box(0,0,1,1)),1.0)
        self.assertEqual(fraction_inside(box(0,0,1,1),box(0,0,0.5,1)),0.5)
    def test_metadata_only_staging(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);db=root/"KL.db";dest=root/"out";dest.mkdir()
            with sqlite3.connect(db) as c:
                c.executescript("""
CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
INSERT INTO pack_meta VALUES ('schema_version','3'),('pack_id','KL'),('pack_name','Kerala'),('pack_version','7');
INSERT INTO place VALUES (1,'Kerala','administrative_boundary','4',NULL,NULL,'Kerala','IN-KL',10.5,76.5);
INSERT INTO place VALUES (9364,'Alamkode Grama Panchayath, Malappuram District','administrative_boundary','5','Ponnani','Malappuram','Kerala','IN-KL',10.5,76.5);
INSERT INTO place VALUES (2,'Village','village',NULL,'Ponnani','Malappuram','Kerala','IN-KL',10.5,76.5);
INSERT INTO place_geometry VALUES (1,1,'10,76;11,76;11,77;10,77;10,76'),(2,9364,'10.2,76.2;10.8,76.2;10.8,76.8;10.2,76.8;10.2,76.2');
INSERT INTO place_geometry_rtree VALUES (1,10,11,76,77),(2,10.2,10.8,76.2,76.8);
""")
                entry={"id":"KL","version":7}
                p=SimpleNamespace(entry=entry,conn=c,rows=rows(c))
                plan={9364:{"admin_level":"8"}}
                new,reg=stage(p,plan,[{"record":p.rows[9364],"affectedSettlementIds":[2]}],root,dest)
                self.assertEqual(new["version"],7)
                self.assertEqual([r["winnerId"] for r in reg],[2,2])
                with sqlite3.connect(root/"KL-after.db") as after:
                    verify_logical(c,after,plan)
                    after.execute("UPDATE place SET name='Unexpected' WHERE id=2")
                    with self.assertRaises(ValueError):verify_logical(c,after,plan)
                with sqlite3.connect(":memory:") as other:
                    c.backup(other)
                    other.execute("UPDATE place SET admin_level='4' WHERE id=9364")
                    with self.assertRaises(ValueError):verify_logical(c,other,{9364:{"admin_level":"4"}})
if __name__=="__main__":unittest.main()
