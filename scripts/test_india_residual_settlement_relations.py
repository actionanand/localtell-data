#!/usr/bin/env python3
"""Verify the no-place-removal contract and exact source relation gates."""
import sqlite3
import unittest

from stage_india_residual_settlement_relations import apply_geometry, relation_plan
from stage_uttarakhand_final_names import rows, table

SQUARE="0,0;0,1;1,1;1,0;0,0"
TRIANGLE="0,0;0,1;1,1;0,0"


class GeometryTests(unittest.TestCase):
    def setUp(self):
        self.a=sqlite3.connect(":memory:"); self.b=sqlite3.connect(":memory:")
        self.addCleanup(self.a.close); self.addCleanup(self.b.close)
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
          (3,'Village','village','10','Taluk','District','State','IN-TN',0.5,0.5);
        INSERT INTO place_geometry VALUES
          (1,1,'0,0;0,1;1,1;1,0;0,0'),
          (2,2,'0,0;0,1;1,1;1,0;0,0'),
          (3,3,'0,0;0,1;1,1;1,0;0,0');
        INSERT INTO place_geometry_rtree VALUES (1,0,1,0,1),(2,0,1,0,1),(3,0,1,0,1);
        """)
        self.a.backup(self.b)

    def test_only_reviewed_rings_changed_all_place_rows_retained(self):
        apply_geometry(self.a,self.b,{2:None,3:(3,TRIANGLE)},4)
        self.assertEqual(rows(self.a),rows(self.b))
        self.assertEqual(table(self.b,"place_geometry"),[(1,1,SQUARE),(3,3,TRIANGLE)])
        self.assertEqual(dict(table(self.b,"pack_meta"))["pack_version"],"5")
        self.assertEqual(table(self.b,"place_geometry_rtree"),[(1,0.,1.,0.,1.),(3,0.,1.,0.,1.)])

    def test_state_ring_never_edited(self):
        with self.assertRaises(ValueError): apply_geometry(self.a,self.b,{1:None},4)
        self.assertEqual(table(self.a,"place_geometry"),table(self.b,"place_geometry"))

    def test_owner_cannot_change(self):
        with self.assertRaises(ValueError): apply_geometry(self.a,self.b,{2:(3,TRIANGLE)},4)
        self.assertEqual(table(self.a,"place_geometry"),table(self.b,"place_geometry"))
        self.assertEqual(table(self.a,"place_geometry_rtree"),table(self.b,"place_geometry_rtree"))


def hr_detail():
    return {"packId":"HR","record":{"id":2442,"name":"Vatika City","place_type":"neighbourhood"},
            "relationId":3730390,"matchedMemberWayIds":[280717584],"memberWayIds":[280717584],
            "ownerPointCoveredByRelation":True,"hasHoles":False,"validOuterRingCount":1,
            "quantizedFullRelationRings":[SQUARE],
            "tags":{"name":"Vatika City","type":"boundary","boundary":"administrative","admin_level":"10"},
            "sameNamePeerGeometryEvidence":[],"settlementContainmentChanges":[]}


class SourceTests(unittest.TestCase):
    def test_correct_vatika(self):
        self.assertEqual(relation_plan(hr_detail(),"HR"),{94:(2442,SQUARE)})
    def test_missing_original_member(self):
        d=hr_detail(); d["memberWayIds"]=[]
        with self.assertRaises(ValueError): relation_plan(d,"HR")
    def test_invalid_source_or_ambiguous_coverage(self):
        for key,value in (("hasHoles",True),("ownerPointCoveredByRelation",False),
                          ("settlementContainmentChanges",[{"id":7}])):
            d=hr_detail(); d[key]=value
            with self.assertRaises(ValueError): relation_plan(d,"HR")


if __name__=="__main__": unittest.main()
