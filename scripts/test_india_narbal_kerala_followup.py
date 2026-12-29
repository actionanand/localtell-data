#!/usr/bin/env python3
import copy
import sqlite3
import unittest
from collections import defaultdict
from types import SimpleNamespace
from stage_india_narbal_kerala_followup import (NARBAL,WARD,WARD_NAME,narbal_plan,ward_plan,
    overlap_groups,verify_logical,allowed)
try:
    from shapely.geometry import box
except ImportError:
    box=None

class FollowupTest(unittest.TestCase):
    def fixture(self):
        rows={};raw=defaultdict(dict);ref=[];ev=[]
        for i,n,l in ((4687,"Narbal Tehsil","6"),(4801,"Beerwah Tehsil","6"),(4736,"Budgam","5"),(4727,"Jammu and Kashmir","4")):
            rows[i]={"name":n,"place_type":"administrative_boundary","admin_level":l}
            raw[i]={i:"ring"}
        for i,(n,c,v) in NARBAL.items():
            r={"id":i,"name":n,"place_type":"village","state_code":"IN-JK","district":"Budgam",
               "sub_district":"Beerwah Tehsil","admin_level":None,"latitude":34.0,"longitude":74.0}
            rows[i]=r
            ev.append({"packId":"JK","record":r,"flags":{"hierarchyReview":["overlapping_sub_district_polygons"]},
                       "containingAdministrativePolygons":[{"id":x,"name":rows[x]["name"],"level":rows[x]["admin_level"]}
                                                           for x in (4687,4801,4736)]})
            ref.append({"packId":"JK","record":r,"ownedGeometryIds":[],
                        "referenceSubdistricts":[{"district":"Budgam","subdistrict":"Beerwah"}],
                        "lgdNameEvidence":[{"matches":[{"district_name":"Budgam","village_code":c,"subdistrict_code":"6813",
                            "state_name":"Jammu And Kashmir","subdistrict_name":"Narbal","village_name":v}]}]})
        p=SimpleNamespace(rows=rows,raw=raw,canonical={4727},admin={4687,4801,4736,4727},
                          hits=lambda y,x:{4687,4801,4736,4727})
        return p,{"rows":ev},{"records":ref}
    def test_narbal_corroboration(self):
        p,e,r=self.fixture();plan,details=narbal_plan(p,e,r)
        self.assertEqual(set(plan),set(NARBAL));self.assertEqual(len(details),6)
        self.assertEqual(len(overlap_groups(e)),1)
        self.assertEqual(len(overlap_groups(e)[0]["affectedRecordIds"]),6)
    def test_bad_parent_or_identity_fails_closed(self):
        p,e,r=self.fixture();p.hits=lambda y,x:{4801,4736,4727}
        with self.assertRaises(ValueError):narbal_plan(p,e,r)
        p,e,r=self.fixture();r["records"][0]["lgdNameEvidence"][0]["matches"][0]["subdistrict_name"]="Beerwah"
        with self.assertRaises(ValueError):narbal_plan(p,e,r)
    def test_logical_metadata_only(self):
        a=sqlite3.connect(":memory:");b=sqlite3.connect(":memory:")
        a.executescript("""
CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,sub_district TEXT,latitude REAL,longitude REAL);
CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER,geometry TEXT);
INSERT INTO place VALUES (686,'kawoosa Khalisa','village',NULL,'Beerwah Tehsil',34.1,74.6);
INSERT INTO place VALUES (9375,'Ward 18, Changaramkulam Town, Alamkode Grama Panchayath, Malappuram District','administrative_boundary','6','Ponnani',10.8,76);
INSERT INTO place_geometry VALUES (228,9375,'ring');
""")
        a.backup(b)
        change={686:{"sub_district":"Narbal Tehsil"}}
        b.execute("UPDATE place SET sub_district='Narbal Tehsil' WHERE id=686")
        verify_logical(a,b,"JK",change)
        b.execute("UPDATE place_geometry SET geometry='changed'")
        with self.assertRaises(ValueError):verify_logical(a,b,"JK",change)
        with self.assertRaises(ValueError):allowed("JK",686,{"latitude":34.11},{"place_type":"village","sub_district":"Beerwah Tehsil"})
        a.close();b.close()
    @unittest.skipIf(box is None,"Shapely unavailable")
    def test_ward_representative_inside_existing_areas(self):
        # A representative outside its ward but inside the taluk, district and state.
        r={"id":WARD,"name":WARD_NAME,"admin_level":"6","place_type":"administrative_boundary",
           "latitude":3.5,"longitude":3.5}
        z={"id":1440,"latitude":1.5,"longitude":1.5,"sub_district":"Ponnani"}
        geoms={WARD:box(1,1,2,2),9364:box(0,0,3,3),1:box(0,0,5,5),2:box(0,0,4,4),3:box(0,0,4,4)}
        rows={WARD:r,9364:{"name":"Alamkode Grama Panchayath, Malappuram District","admin_level":"8","place_type":"administrative_boundary"},
            1:{"name":"Kerala","admin_level":"4"},2:{"name":"Malappuram","admin_level":"5"},
            3:{"name":"Ponnani","admin_level":"6"},1440:z}
        from shapely.geometry import Point
        from shapely.ops import unary_union
        p=SimpleNamespace(rows=rows,raw={WARD:{228:"ring"}},rings={228:(WARD,[(1,1),(1,2),(2,2),(2,1),(1,1)])},
            admin=set(geoms),canonical={1},settlements=[z],area=lambda ids:unary_union([geoms[i] for i in ids]),
            hits=lambda y,x:{i for i,g in geoms.items() if g.covers(Point(x,y))})
        role={"keralaRoleDecisions":[{"record":r,"geometryIds":[228],"parentId":9364,"wardNumber":18,
            "affectedSettlementIds":[1440],"directAssignmentIds":[],"checks":{"representativeInsideOwnAndParent":False},
            "disposition":"preserve_pending_coverage_or_identity"}]}
        plans,d=ward_plan(p,role,box(0,0,5,5))
        self.assertEqual(plans[WARD]["admin_level"],"10")
        self.assertTrue(geoms[WARD].contains(Point(plans[WARD]["longitude"],plans[WARD]["latitude"])))
        empty,_=ward_plan(p,role,box(4,4,5,5));self.assertEqual(empty,{})
if __name__=="__main__":unittest.main()
