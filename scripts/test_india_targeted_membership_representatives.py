#!/usr/bin/env python3
"""Regression tests: coordinate edits are permitted only for five admin representatives."""
from pathlib import Path
import sqlite3
import tempfile
import unittest
from stage_india_targeted_membership_representatives import (
    BEAWAR, REP_IDS, approved_fields, stage_one, verify_logical)
from state_tools import sha256,gzip_deterministic

class MembershipRepresentativeTests(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(len(BEAWAR),24)
        self.assertEqual(len(set(BEAWAR.values())),24)
        self.assertEqual(sum(map(len,REP_IDS.values())),5)
        self.assertNotIn(15429,BEAWAR)
        self.assertNotIn(33675,BEAWAR)
    def test_no_settlement_move(self):
        for code,i,r in [("MH",34550,{"place_type":"village"}),("MH",34398,{"place_type":"administrative_boundary"}),
                         ("GJ",34550,{"place_type":"administrative_boundary"})]:
            with self.assertRaises(ValueError):
                approved_fields(code,i,{"latitude":1,"longitude":2},r)
        approved_fields("MH",34550,{"latitude":1,"longitude":2},{"place_type":"administrative_boundary"})
        with self.assertRaises(ValueError):
            approved_fields("MH",34550,{"latitude":1,"longitude":2,"name":"wrong"},{"place_type":"administrative_boundary"})
    def test_stage_admin_point_and_membership(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);db=d/"sample.db";dest=d/"out";dest.mkdir()
            with sqlite3.connect(db) as c:
                c.executescript("""
CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
INSERT INTO pack_meta VALUES ('schema_version','3'),('pack_id','MH'),('pack_name','Maharashtra'),('pack_version','6');
INSERT INTO place VALUES (1,'Maharashtra','administrative_boundary','4',NULL,NULL,'Maharashtra','IN-MH',21,72);
INSERT INTO place VALUES (34550,'Kudal Taluka','administrative_boundary','6','Kudal Taluka','Sindhudurg','Maharashtra','IN-MH',19,70);
INSERT INTO place VALUES (2,'Village','locality',NULL,'Old','Old District','Maharashtra','IN-MH',21,72);
INSERT INTO place_geometry VALUES (1,1,'20,71;22,71;22,73;20,73;20,71');
INSERT INTO place_geometry VALUES (2,34550,'20.5,71.5;21.5,71.5;21.5,72.5;20.5,72.5;20.5,71.5');
INSERT INTO place_geometry_rtree VALUES (1,20,22,71,73),(2,20.5,21.5,71.5,72.5);
""")
                cur=c.execute("SELECT * FROM place")
                data={r[0]:dict(zip([x[0] for x in cur.description],r)) for r in cur}
            arc=d/"input.gz";gzip_deterministic(db,arc)
            entry={"id":"MH","version":6,"sha256":sha256(arc),"compressedBytes":arc.stat().st_size,"uncompressedBytes":db.stat().st_size}
            new,qa=stage_one("MH",arc,entry,{"version":5},
                {34550:(data[34550],{"latitude":21.0,"longitude":72.0},["test"]),
                 2:(data[2],{"sub_district":"New"},["test"])},d,dest)
            self.assertEqual(new["version"],6)
            self.assertEqual(qa["removedRecords"],0)
            self.assertTrue(qa["allOtherRowsSchemaGeometryAndRTreeUnchanged"])
            self.assertEqual([r["winnerId"] for r in qa["coordinateRegressions"]],[2,None,2])
            self.assertIn("sub_district: New",qa["coordinateRegressions"][0]["after"])
            with sqlite3.connect(db) as a,sqlite3.connect(":memory:") as b:
                a.backup(b);b.execute("UPDATE place SET latitude=21.1 WHERE id=2")
                with self.assertRaises(ValueError):verify_logical(a,b,{},6,"MH")

if __name__=="__main__":unittest.main()
