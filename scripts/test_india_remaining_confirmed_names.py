#!/usr/bin/env python3
"""Exact reviewed identities, conservative retention, and name-only DB staging."""
import copy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from stage_india_remaining_confirmed_names import plan
from stage_india_targeted_membership_representatives import stage_one
from state_tools import gzip_deterministic,sha256

FIXTURE=Path(__file__).resolve().parents[1]/"documentation/reviews/IN-remaining-source-name-evidence.json"

class RemainingNameTests(unittest.TestCase):
    def setUp(self):
        self.report=json.loads(FIXTURE.read_text())
        self.actual={n["record"]["id"]:copy.deepcopy(n["record"]) for n in self.report["nameReview"] if n["packId"]=="AP"}
    def test_reviewed_scope(self):
        changes,decisions=plan(self.report,self.actual)
        self.assertEqual({i:z[1] for i,z in changes.items()},{
            6942:{"name":"Kattravadlapalle"},21734:{"name":"Koderuvarlpalem"},
            35883:{"name":"Yerrappa Garipalle"},35984:{"name":"Cherukumallu"}})
        self.assertEqual(len(decisions),14)
        self.assertEqual(sum(not d["changes"] for d in decisions),10)
        self.assertEqual(sum(d["packId"]=="KL" and not d["changes"] for d in decisions),8)
    def test_reject_changed_record(self):
        self.actual[6942]["latitude"]+=0.00001
        with self.assertRaises(ValueError):plan(self.report,self.actual)
    def test_reject_wrong_historical_source(self):
        n=next(n for n in self.report["nameReview"] if n["record"]["id"]==6942)
        n["history"]["versions"][1]["sameStoredPoint"]=False
        with self.assertRaises(ValueError):plan(self.report,self.actual)
    def test_reject_wrong_scope(self):
        self.report["summary"]["sourceHistoryErrors"]=1
        with self.assertRaises(ValueError):plan(self.report,self.actual)
    def test_name_only_db_stage(self):
        changes,_=plan(self.report,self.actual)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);db=root/"original.db";dest=root/"result";dest.mkdir()
            with sqlite3.connect(db) as c:
                c.executescript("""
CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
INSERT INTO pack_meta VALUES ('schema_version','3'),('pack_id','AP'),('pack_name','Andhra Pradesh'),('pack_version','7');
INSERT INTO place VALUES (1,'Andhra Pradesh','administrative_boundary','4',NULL,NULL,'Andhra Pradesh','IN-AP',16,80);
INSERT INTO place_geometry VALUES (1,1,'11,75;20,75;20,86;11,86;11,75');
INSERT INTO place_geometry_rtree VALUES (1,11,20,75,86);
""")
                for r in self.actual.values():
                    c.execute("INSERT INTO place VALUES (:id,:name,:place_type,:admin_level,:sub_district,:district,:state,:state_code,:latitude,:longitude)",r)
            arc=root/"original.db.gz";gzip_deterministic(db,arc)
            entry={"id":"AP","version":7,"sha256":sha256(arc),"compressedBytes":arc.stat().st_size,"uncompressedBytes":db.stat().st_size}
            new,qa=stage_one("AP",arc,entry,{"version":6},changes,root,dest)
            self.assertEqual(new["version"],7)
            self.assertEqual(qa["changedRecords"],4)
            self.assertEqual(qa["removedRecords"],0)
            self.assertEqual(qa["records"],6)
            self.assertEqual(qa["geometryRows"],1)
            self.assertTrue(qa["allOtherRowsSchemaGeometryAndRTreeUnchanged"])
            self.assertEqual(len(qa["coordinateRegressions"]),4)

if __name__=="__main__":
    unittest.main()
