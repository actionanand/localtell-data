#!/usr/bin/env python3
import sqlite3
import unittest
from stage_india_belagavi_owner import (CANDIDATE, SOI, MH_ID, KA_ID, MH_RINGS, KA_RINGS,
    OSM_ID, validate_evidence, remove_owner)
from stage_uttarakhand_final_names import rows,table


def fixture():
    a={"id":MH_ID,"name":"Belagavi taluku","place_type":"administrative_boundary","admin_level":"6",
       "district":"Kolhapur","sub_district":"Chandgad","state":"Maharashtra","state_code":"IN-MH",
       "latitude":15.8,"longitude":74.3}
    c=dict(a,id=KA_ID,district="Belagavi",sub_district="Belagavi taluku",state="Karnataka",state_code="IN-KA")
    h={"record":dict(a,id=2087,name="Dhamne",place_type="village",admin_level=None),"hasMatchingDistrict":True,
       "hasMatchingSubdistrict":True,"alternativeAdminIds":[34160,34187,34210]}
    b={"maharashtraOwner":a,"karnatakaOwner":c,"sameRepresentative":True,"mhGeometryIds":sorted(MH_RINGS),
       "kaGeometryIds":sorted(KA_RINGS),"exactStoredRingMultiset":False,
       "mhOwnerInsideKAReferenceKm2":911.7,"mhOwnerInsideMHReferenceKm2":3.9,"mhOwnerInsideRetainedMHStateGateKm2":16.9,
       "mhAreaWithoutAlternativeLevel6Km2":0,"geometryComparison":{"oldKm2":915.66,"overlapKm2":912.23},
       "kaCounterpartSettlementCount":157,"mhOtherRowsAssignedBelagavi":[],"mhRecordsInOwner":[h],
       "stateGateAndSettlementWinnerInputsUnchangedByAdminOnlyRemoval":True,
       "kaComparedWithFullSource":{"oldOutsideNewKm2":0.026,"newOutsideOldKm2":0.008,"overlapKm2":1021.627,"newKm2":1021.635}}
    s={"ownerId":MH_ID,"sourceType":"relation","sourceId":OSM_ID,"outerRingCount":2,"innerRingCount":0,
       "tags":{"name":"Belagavi taluku","admin_level":"6","boundary":"administrative","ref:LGD:subdistrict":"5438"},
       "settlementRepresentativesAdded":[],"settlementRepresentativesLost":[],
       "geometryComparison":{"oldKm2":915.66,"overlapKm2":912.2},"fullSourceInsideSOIKm2":3.91,"fullSourceOutsideSOIKm2":1017.72,
       "storedRingMatches":[{"geometryId":488,"exactSourceOrBuilderRing":True},{"geometryId":489,"exactSourceOrBuilderRing":False}]}
    return {"candidateManifestSha256":CANDIDATE,"soiReferenceSha256":SOI,"reviewOnly":True,
            "databaseModified":False,"releasePublished":False,"sourceErrors":[],"authorizedRemovals":0,
            "belagavi":b,"sourceResults":{"MH":[s]}}


def db_fixture():
    d=sqlite3.connect(":memory:")
    d.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
        INSERT INTO pack_meta VALUES('pack_version','6');
        CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,
          sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
        CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
        CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
        INSERT INTO place VALUES(34191,'Belagavi taluku','administrative_boundary','6','Chandgad','Kolhapur','Maharashtra','IN-MH',15.8,74.3);
        INSERT INTO place VALUES(1,'Maharashtra','administrative_boundary','4',NULL,NULL,'Maharashtra','IN-MH',15.8,74.3);
        INSERT INTO place VALUES(2087,'Dhamne','village',NULL,'Chandgad','Kolhapur','Maharashtra','IN-MH',15.8,74.3);
        INSERT INTO place_geometry VALUES(488,34191,'r1'),(489,34191,'r2'),(1,1,'state'),(3,2087,'settlement');
        INSERT INTO place_geometry_rtree VALUES(488,0,1,0,1),(489,0,1,0,1),(1,0,1,0,1),(3,0,1,0,1);
    """)
    return d


class Stage(unittest.TestCase):
    def test_evidence_accepts_corroborated_nonidentical_geometry(self):
        b,s=validate_evidence(fixture())
        self.assertEqual(b["karnatakaOwner"]["id"],KA_ID)
        self.assertEqual(s["sourceId"],OSM_ID)

    def test_reject_any_missing_coverage(self):
        for field,value in (("mhAreaWithoutAlternativeLevel6Km2",0.00001),
                            ("mhOtherRowsAssignedBelagavi",[{}]),("kaCounterpartSettlementCount",0),
                            ("sameRepresentative",False)):
            d=fixture();d["belagavi"][field]=value
            with self.assertRaises(ValueError):validate_evidence(d)

    def test_reject_missing_source_identity(self):
        d=fixture();d["sourceResults"]["MH"][0]["tags"]["ref:LGD:subdistrict"]="1"
        with self.assertRaises(ValueError):validate_evidence(d)

    def test_reject_nonmatching_dhamne_or_ka(self):
        d=fixture();d["belagavi"]["mhRecordsInOwner"][0]["hasMatchingSubdistrict"]=False
        with self.assertRaises(ValueError):validate_evidence(d)
        d=fixture();d["belagavi"]["kaComparedWithFullSource"]["oldOutsideNewKm2"]=10
        with self.assertRaises(ValueError):validate_evidence(d)

    def test_exact_deletion_and_all_other_data_preserved(self):
        before=db_fixture();after=sqlite3.connect(":memory:")
        try:
            before.backup(after)
            remove_owner(before,after,rows(before)[MH_ID])
            self.assertEqual(set(rows(after)),{1,2087})
            self.assertEqual(table(after,"place_geometry"),[(1,1,"state"),(3,2087,"settlement")])
            self.assertEqual(table(after,"pack_meta"),table(before,"pack_meta"))
        finally:before.close();after.close()

    def test_reject_extra_geometry(self):
        before=db_fixture();after=sqlite3.connect(":memory:")
        try:
            before.execute("INSERT INTO place_geometry VALUES(490,34191,'extra')");before.commit()
            before.backup(after)
            with self.assertRaises(ValueError):remove_owner(before,after,rows(before)[MH_ID])
            self.assertIn(MH_ID,rows(after))
        finally:before.close();after.close()


if __name__=="__main__":unittest.main()
