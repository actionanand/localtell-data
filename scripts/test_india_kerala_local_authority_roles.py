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
    PARENTS, WARD_IDS, REVIEW_IDS, PRIOR_REMOVED_ID, PRIOR_REMOVED_RING,
    PRIOR_REMOVED_NAME, PRIOR_REMOVED_WAY, PREDECESSOR,
    parent_and_ward, fraction_inside, verify_logical, stage, reconcile_scope)
from stage_uttarakhand_final_names import rows
from state_tools import sha256,gzip_deterministic

class RoleTests(unittest.TestCase):
    def prior_artifact_fixture(self):
        items={i:{"record":{"id":i}} for i in REVIEW_IDS}
        items[PRIOR_REMOVED_ID]={"record":{"id":PRIOR_REMOVED_ID,
            "name":PRIOR_REMOVED_NAME,"admin_level":"6"},
            "geometryEvidence":[{"geometryId":PRIOR_REMOVED_RING,"polygonValid":False}],
            "affectedHierarchyRows":0,"containedSettlementIds":[],"affectedSettlementIds":[]}
        p=SimpleNamespace(rows={i:a["record"] for i,a in items.items() if i!=PRIOR_REMOVED_ID},
                          raw={},rings={},rtree={})
        qa={"sourceManifestSha256":PREDECESSOR,
            "candidateManifestSha256":"f803108367dcdfc3e15a8f459d692bbd9b6ce64cd83d3c3d7f72d4b56ab395fc",
            "reviewOnly":True,"releasePublished":False,"packs":{"KL":{
                "removedAdministrativePlaceIds":[PRIOR_REMOVED_ID],"removedGeometryIds":[PRIOR_REMOVED_RING],
                "invalidRingsBefore":12,"invalidRingsAfter":11,"retainedAssignedSettlementIds":[],
                "coordinateRegressions":3,"allSettlementRowsAndGeometriesUnchanged":True,
                "stateGateUnchanged":True,"otherLogicalRowsAndRTreeUnchanged":True,
                "geographicValidatorPassed":True,"gzipRoundTripPassed":True}}}
        return p,items,qa

    def test_verified_historical_removal_is_not_a_new_deletion(self):
        p,items,qa=self.prior_artifact_fixture()
        current,decision=reconcile_scope(p,items,qa)
        self.assertEqual(set(current),REVIEW_IDS-{PRIOR_REMOVED_ID})
        self.assertEqual(len(current),42)
        self.assertEqual(decision["historicalOsmWayId"],PRIOR_REMOVED_WAY)
        self.assertEqual(decision["changes"],{})
        self.assertEqual(decision["disposition"],"previously_removed_verified_open_way_artifact")
        self.assertEqual(len(items),43)

    def test_unexpected_missing_owner_or_reappearance_stops(self):
        p,items,qa=self.prior_artifact_fixture()
        p.rows.pop(9362)
        with self.assertRaises(ValueError):reconcile_scope(p,items,qa)
        p,items,qa=self.prior_artifact_fixture()
        p.rows[PRIOR_REMOVED_ID]=items[PRIOR_REMOVED_ID]["record"]
        with self.assertRaises(ValueError):reconcile_scope(p,items,qa)

    def test_residual_geometry_or_changed_evidence_stops(self):
        p,items,qa=self.prior_artifact_fixture()
        p.rings[PRIOR_REMOVED_RING]=(9362,[])
        with self.assertRaises(ValueError):reconcile_scope(p,items,qa)
        p,items,qa=self.prior_artifact_fixture()
        p.rtree[PRIOR_REMOVED_RING]=[]
        with self.assertRaises(ValueError):reconcile_scope(p,items,qa)
        p,items,qa=self.prior_artifact_fixture()
        qa["packs"]["KL"]["stateGateUnchanged"]=False
        with self.assertRaises(ValueError):reconcile_scope(p,items,qa)
        p,items,qa=self.prior_artifact_fixture()
        items[PRIOR_REMOVED_ID]["geometryEvidence"][0]["polygonValid"]=True
        with self.assertRaises(ValueError):reconcile_scope(p,items,qa)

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
