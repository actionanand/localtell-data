#!/usr/bin/env python3
"""Guard source and geometry replacement scope."""
import sqlite3
import unittest
from stage_india_residual_source_rings import approved_evidence, apply_replacements, actual_owner_hits
from stage_uttarakhand_final_names import rows,table
from review_india_residual_special_cases import non_geometric_members
from review_india_residual_full_relations import owner_geometry_evidence, ring_diagnostics
try:import shapely
except ImportError:shapely=None

def evidence():
    t={"record":{"name":"Taluk","place_type":"administrative_boundary","admin_level":"6"},
       "invalidGeometryIds":[12],"storedRingEvidence":[{}]}
    s={"relationId":100,"sourceGeometryValid":True,"ownerPointCovered":True,"outerRingCount":1,"innerRingCount":0,
       "tags":{"name":"Taluk","boundary":"administrative","admin_level":"6"},"sourceAreaKm2":100,
       "oldParityAreaKm2":100,"intersectionKm2":99.99,"diagnosticRepresentativeCounts":{"oldCovered":1,"sourceCovered":1},
       "invalidStoredRingComparison":[{"geometryId":12,"oldParityAreaKm2":100,"bestSourceComponents":[{
           "sourceComponent":0,"sourceComponentKm2":100,"overlapKm2":99.99,"exactSerializationMatch":False}]}]}
    return t,s

class EvidenceTests(unittest.TestCase):
    def test_report_owner_geometry_evidence_alias(self):
        rings=[{"geometryId":12,"screenedInvalid":True}]
        self.assertEqual(owner_geometry_evidence({"geometryEvidence":rings}),rings)
        self.assertEqual(owner_geometry_evidence({"storedRingEvidence":rings}),rings)
        self.assertEqual(owner_geometry_evidence({"geometryEvidence":rings,"storedRingEvidence":rings}),rings)
        with self.assertRaises(ValueError):owner_geometry_evidence({"geometryEvidence":rings,"storedRingEvidence":[{}]})
        with self.assertRaises(ValueError):owner_geometry_evidence({})

    def test_confirmed(self):
        t,s=evidence();approved_evidence(t,s,(12,"relation",100,0))
    def test_holes_membership_and_wrong_role_held(self):
        for k,v in (("innerRingCount",1),("diagnosticRepresentativeCounts",{"lost":1}),
                    ("tags",{"name":"Taluk","boundary":"administrative","admin_level":"5"}),("intersectionKm2",99)):
            t,s=evidence();s[k]=v
            with self.assertRaises(ValueError):approved_evidence(t,s,(12,"relation",100,0))
    def test_state_never_approved(self):
        t,s=evidence();t["record"]["admin_level"]="4";s["tags"]["admin_level"]="4"
        with self.assertRaises(ValueError):approved_evidence(t,s,(12,"relation",100,0))

class SpecialReviewTests(unittest.TestCase):
    def test_only_subarea_relations_ignored(self):
        data={"elements":[{"type":"relation","id":10,"members":[
            {"type":"relation","role":"subarea","ref":11},
            {"type":"relation","role":"outer","ref":12},
            {"type":"way","role":"outer","ref":13}]}]}
        filtered,ignored,unresolved=non_geometric_members(data,10)
        self.assertEqual([m["ref"] for m in ignored],[11])
        self.assertEqual([m["ref"] for m in unresolved],[12])
        self.assertEqual([m["ref"] for m in filtered["elements"][0]["members"]],[12,13])
        self.assertEqual(len(data["elements"][0]["members"]),3)

@unittest.skipUnless(shapely,"Requires Shapely")
class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.a=sqlite3.connect(":memory:");self.b=sqlite3.connect(":memory:")
        self.addCleanup(self.a.close);self.addCleanup(self.b.close)
        self.a.executescript("""
        CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
        INSERT INTO pack_meta VALUES ('pack_version','5');
        CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,
            sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
        CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
        CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
        INSERT INTO place VALUES (1,'State','administrative_boundary','4',NULL,NULL,'State','IN-TS',1,1),
           (2,'Taluk','administrative_boundary','6','Taluk','District','State','IN-TS',0.2,0.2),
           (3,'Village','village',NULL,'Taluk','District','State','IN-TS',0.2,0.2);
        INSERT INTO place_geometry VALUES (10,1,'0,0;0,2;2,2;2,0;0,0'),
            (12,2,'0,0;1,1;0,1;1,0;0,0'),(13,3,'0,0;0,1;1,1;1,0;0,0');
        INSERT INTO place_geometry_rtree VALUES (10,0,2,0,2),(12,0,1,0,1),(13,0,1,0,1);
        """);self.a.backup(self.b)
    def test_full_report_owner_passes_actual_ring_diagnostics(self):
        from types import SimpleNamespace
        from shapely.geometry import Polygon
        from review_india_admin_source_ways import ring_fingerprint
        before=[(0,0),(1,1),(0,1),(1,0),(0,0)]
        source=[(0,0),(0,1),(1,1),(1,0),(0,0)]
        pack=SimpleNamespace(rings={12:(2,before)})
        evidence=[{"geometryId":12,"screenedInvalid":True,"geometrySha256":
                   ring_fingerprint("0,0;1,1;0,1;1,0;0,0")}]
        region=Polygon([(x,y) for y,x in source])
        raw=ring_diagnostics(pack,{"geometryEvidence":evidence},[source],region)
        normalized=ring_diagnostics(pack,{"storedRingEvidence":evidence},[source],region)
        self.assertEqual(raw,normalized)
        self.assertEqual(normalized["invalidStoredRingComparison"][0]["geometryId"],12)

    def test_only_target_geometry_changes(self):
        apply_replacements(self.a,self.b,{12:(2,'0,0;0,1;1,1;1,0;0,0')},5,6)
        self.assertEqual(rows(self.a),rows(self.b))
        self.assertEqual([r for r in table(self.a,"place_geometry") if r[0]!=12],
                         [r for r in table(self.b,"place_geometry") if r[0]!=12])
        self.assertTrue(actual_owner_hits(self.b,2,0.2,0.2))
    def test_reject_valid_or_state_or_wrong_owner(self):
        for gid,owner in ((10,1),(13,3),(12,3)):
            with self.assertRaises(ValueError):
                apply_replacements(self.a,self.b,{gid:(owner,'0,0;0,1;1,1;1,0;0,0')},5,6)
        self.assertEqual(table(self.a,"place_geometry"),table(self.b,"place_geometry"))

if __name__=="__main__":unittest.main()
