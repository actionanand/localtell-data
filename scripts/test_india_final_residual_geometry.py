#!/usr/bin/env python3
"""Scope, preservation and explicit hierarchy correction tests."""
import sqlite3
import unittest
from stage_india_final_residual_geometry import REMOVE,REPAIR,ASSIGN,apply,EXPECTED,same_display_switch
from stage_uttarakhand_final_names import rows,table

class FinalStageTests(unittest.TestCase):
    def fixture(self,pack,places,rings):
        a=sqlite3.connect(":memory:");b=sqlite3.connect(":memory:");self.addCleanup(a.close);self.addCleanup(b.close)
        a.executescript("""
          CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
          INSERT INTO pack_meta VALUES ('pack_version','5');
          CREATE TABLE place(id INTEGER PRIMARY KEY,name,place_type,admin_level,sub_district,district,state,state_code,latitude,longitude);
          CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
          CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
        """)
        a.executemany("INSERT INTO place VALUES (?,?,?,?,?,?,?,?,?,?)",places)
        a.executemany("INSERT INTO place_geometry VALUES (?,?,?)",rings)
        from build_geographic_pack import bbox
        from test_locality_lookup import parse_ring
        a.executemany("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",[(g,*bbox(parse_ring(r))) for g,_,r in rings])
        a.commit();a.backup(b);return a,b

    def test_exact_scope(self):
        self.assertEqual(sum(EXPECTED.values()),5)
        self.assertEqual(sum(map(len,REMOVE.values())),3)
        self.assertEqual(len(REPAIR),2)
        self.assertEqual(len(ASSIGN),5)
        self.assertIsNone(ASSIGN[20120][2])

    def test_only_exact_baladiya_display_equivalent_switch(self):
        a={"id":3604,"name":"બળધિયા (Baladiya)","place_type":"village","admin_level":None,
           "state":"Gujarat","state_code":"IN-GJ","district":"Kutch","sub_district":"Bhuj Taluka",
           "latitude":23.09342467181447,"longitude":69.60901411277106}
        b=dict(a,id=3605,latitude=23.09173015,longitude=69.60275705897138)
        self.assertTrue(same_display_switch(a,b))
        self.assertFalse(same_display_switch(b,a))
        self.assertFalse(same_display_switch(a,dict(b,id=3606)))
        for k,v in (("name","Other"),("sub_district","Other"),("district","Other"),("place_type","town"),("state_code","IN-RJ")):
            self.assertFalse(same_display_switch(a,dict(b,**{k:v})))
        self.assertFalse(same_display_switch(a,None))

    def test_cg_only_wrong_admin_deleted(self):
        a,b=self.fixture("CG",[
            (5203,"Raidih","administrative_boundary","6","Raidih","Jashpur","Chhattisgarh","IN-CG",22,84),
            (1,"Village","village",None,"Jashpur Tahsil","Jashpur","Chhattisgarh","IN-CG",22,84)],
            [(212,5203,"22,84;23,85;22,85;22,84")])
        apply(a,b,"CG",{}, {5203:212},{},5,6)
        self.assertEqual(rows(b),{1:rows(a)[1]})
        self.assertFalse(table(b,"place_geometry"));self.assertFalse(table(b,"place_geometry_rtree"))

    def test_no_unconfirmed_settlement_removal(self):
        a,b=self.fixture("CG",[
            (5203,"Raidih","village",None,"Raidih","Jashpur","Chhattisgarh","IN-CG",22,84)],
            [(212,5203,"22,84;23,85;22,85;22,84")])
        with self.assertRaises(ValueError):apply(a,b,"CG",{}, {5203:212},{},5,6)
        self.assertEqual(rows(a),rows(b))

    def test_genuine_owner_preserved_and_only_invalid_rings_replaced(self):
        a,b=self.fixture("GJ",[
            (3605,"બળધિયા (Baladiya)","village",None,"Bhuj Taluka","Kutch","Gujarat","IN-GJ",23,69),
            (3992,"Chorasi Taluka","administrative_boundary","6","Katargam Taluka","Surat","Gujarat","IN-GJ",21,72)],
            [(121,3605,"0,0;1,1;0,1;1,0;0,0"),(662,3992,"0,0;0,1;1,0;0,0"),
             (663,3992,"0,0;1,1;0,1;1,0;0,0"),(664,3992,"1,1;1,2;2,1;1,1")])
        raws=["0,0;0.5,0.5;1,0;0,0","0,1;0.5,0.5;1,1;0,1"]
        mp=apply(a,b,"GJ",{121:(3605,raws),663:(3992,raws)},{},{},5,5)
        self.assertEqual(rows(a),rows(b));self.assertEqual(mp,{121:[121,665],663:[663,666]})
        self.assertEqual([r for r in table(a,"place_geometry") if r[0] in (662,664)],
                         [r for r in table(b,"place_geometry") if r[0] in (662,664)])

    def test_rj_only_verified_fields_change(self):
        places=[(36704,"Chachaura Tahsil","administrative_boundary","6","Chachaura Tahsil","Jhalawar","Rajasthan","IN-RJ",24,76),
                (36763,"Neemuch Nagar Tehsil","administrative_boundary","6","Neemuch Nagar Tehsil","Pratapgarh","Rajasthan","IN-RJ",24,74)]
        for i,s in ASSIGN.items():
            places.append((i,s[-1],"village",None,s[0],"Pratapgarh" if i==22466 else "Jhalawar","Rajasthan","IN-RJ",24,75))
        a,b=self.fixture("RJ",places,[(438,36704,"0,0;0,1;1,0;0,0"),(498,36763,"0,0;0,1;1,0;0,0")])
        apply(a,b,"RJ",{}, {36704:438,36763:498},{i:s[1] for i,s in ASSIGN.items()},5,5)
        self.assertEqual(rows(b),{i:dict(rows(a)[i],sub_district=s[1]) for i,s in ASSIGN.items()})

if __name__=="__main__":unittest.main()
