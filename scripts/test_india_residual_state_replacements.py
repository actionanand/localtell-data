#!/usr/bin/env python3
"""Test the state gate mutation guard and complete-source relation assembly."""
import sqlite3
import unittest
from unittest.mock import patch

from stage_india_residual_state_replacements import accept_preview, apply_state, gate, ZERO_FIELDS, EMPTY_FIELDS
from review_india_residual_full_relations import relation_source
from stage_uttarakhand_final_names import rows, table

try:
    import shapely
except ImportError:
    shapely=None

def preview():
    return dict(candidateIds=list(range(11)),canonicalOwnerIds=[999],quantizedRingCount=27,
        polygonPartCount=27,changedRepresentativeGates=[],changedGridGates=[],
        **{k:0 for k in ZERO_FIELDS},**{k:[] for k in EMPTY_FIELDS})

class PreviewTests(unittest.TestCase):
    def test_safe_preview(self):
        accept_preview("KL",preview())

    def test_reject_coverage_loss(self):
        for k in ZERO_FIELDS:
            d=preview();d[k]=0.000001
            with self.assertRaises(ValueError):accept_preview("KL",d)

    def test_reject_unconfirmed_grid_change(self):
        for s in (dict(before=True,previewAfter=False,insideHomeSOI=True,neighborCorroboration=["KA"]),
                  dict(before=True,previewAfter=False,insideHomeSOI=False,neighborCorroboration=[]),
                  dict(before=False,previewAfter=True,insideHomeSOI=False,neighborCorroboration=["KA"])):
            d=preview();d["changedGridGates"]=[s]
            with self.assertRaises(ValueError):accept_preview("KL",d)

@unittest.skipUnless(shapely,"Requires Shapely")
class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.a=sqlite3.connect(":memory:");self.b=sqlite3.connect(":memory:")
        self.addCleanup(self.a.close);self.addCleanup(self.b.close)
        self.a.executescript("""
        CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
        INSERT INTO pack_meta VALUES ('pack_version','7');
        CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,
          sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
        CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
        CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
        INSERT INTO place VALUES
          (1,'Kerala','administrative_boundary','4',NULL,NULL,'Kerala','IN-KL',0.5,0.5),
          (2,'Border','administrative_boundary','4',NULL,NULL,'Kerala','IN-KL',1.5,0.5),
          (3,'Village','village',NULL,'Taluk','District','Kerala','IN-KL',0.5,0.5),
          (4,'Other','administrative_boundary','4',NULL,NULL,'Kerala','IN-KL',0.5,0.5);
        INSERT INTO place_geometry VALUES
          (1,1,'0,0;0,1;1,1;1,0;0,0'),
          (2,2,'1,0;2,1;1,1;2,0;1,0'),
          (4,4,'0,0;0,1;1,1;1,0;0,0');
        INSERT INTO place_geometry_rtree VALUES (1,0,1,0,1),(2,1,2,0,1),(4,0,1,0,1);
        """)
        self.a.backup(self.b)

    @patch.dict("stage_india_residual_state_replacements.COUNTS",{"KL":(1,1)})
    def test_only_confirmed_artifact_removed(self):
        new=apply_state(self.a,self.b,1,{2:2},["1,0;1.5,0.5;2,0;1,0"],"KL")
        self.assertEqual(set(rows(self.b)),{1,3,4})
        self.assertEqual(set(new),{5})
        self.assertTrue(gate(self.b,0.5,0.5))
        self.assertEqual(table(self.a,"pack_meta"),table(self.b,"pack_meta"))

    @patch.dict("stage_india_residual_state_replacements.COUNTS",{"KL":(1,1)})
    def test_valid_state_or_settlement_not_removed(self):
        for ids in ({4:4},{1:1},{3:3}):
            with self.assertRaises(ValueError):
                apply_state(self.a,self.b,1,ids,["1,0;1.5,0.5;2,0;1,0"],"KL")
        self.assertEqual(rows(self.a),rows(self.b))

@unittest.skipUnless(shapely,"Requires Shapely")
class RelationTests(unittest.TestCase):
    def data(self):
        ring=[{"lat":y,"lon":x} for y,x in [(0,0),(0,1),(1,1),(1,0),(0,0)]]
        return {"elements":[{"type":"relation","id":10,"members":[{"type":"way","ref":20,"role":"outer"}]},
             {"type":"way","id":20,"nodes":[1,2,3,4,1],"geometry":ring}]}

    def test_complete_closed_relation(self):
        _,g,outer,inner=relation_source(self.data(),10)
        self.assertEqual((g.area,len(outer),len(inner)),(1,1,0))

    def test_missing_member_not_forced_closed(self):
        d=self.data();d["elements"][1]["nodes"][-1]=5
        with self.assertRaises(ValueError):relation_source(d,10)

    def test_nested_member_not_guessed(self):
        d=self.data();d["elements"][0]["members"].append({"type":"relation","ref":11,"role":"outer"})
        with self.assertRaises(ValueError):relation_source(d,10)

if __name__=="__main__":unittest.main()
