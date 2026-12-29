#!/usr/bin/env python3
"""Regression tests for conservative membership / name staging and DH alias handling."""
import sqlite3
import tempfile
from pathlib import Path
import unittest
from stage_india_targeted_semantic import stage_one,fallback,verify_logical,FALLBACKS,NAMES,HIERARCHY
from state_tools import gzip_deterministic,sha256

class SemanticTests(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(sum(map(len,FALLBACKS.values())),27)
        self.assertEqual(len(NAMES),10)
        self.assertEqual(len(HIERARCHY),24)
        self.assertNotIn(("TN",11479),HIERARCHY) # Tiruchirappalli enclave, not a geographic-only rewrite
        self.assertNotIn(("TN",11478),HIERARCHY) # same-name villages in both districts
        self.assertNotIn(("KA",21197),NAMES) # genuine camp

    def test_fallback_needs_district_and_no_actual_name(self):
        q={"record":{"name":"Village","district":"Pune"},"ownedGeometryIds":[],
           "osm":{"exactNameMatches":[{"type":"node","distanceMetres":0,"tags":{"name":"Village"}}]},
           "referenceSubdistricts":[{"district":"Pune"}],
           "actualContainingAdminRecords":[{"admin_level":"5","name":"Pune"}]}
        self.assertEqual(fallback(q),"Administrative area: Pune district")
        q["osm"]["exactNameMatches"][0]["tags"]["name:en"]="Real local name"
        with self.assertRaises(ValueError):fallback(q)

    def test_dh_split_union_not_guess(self):
        try:
            from shapely.geometry import mapping,box
            from review_india_targeted_admin_coverage import dh_reference
        except ModuleNotFoundError as exc:self.skipTest(str(exc))
        def feature(n,g):return {"properties":{"name":n},"geometry":mapping(g)}
        a=feature("Dadra & Nagar Haveli",box(0,0,1,1))
        b=feature("Daman and Diu",box(3,3,4,4))
        geo,props=dh_reference([a,b])
        self.assertEqual(geo.area,2);self.assertEqual(len(props),2)
        with self.assertRaises(ValueError):dh_reference([a])

    def test_stage_fields_and_lookup(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);db=d/"sample.db";dest=d/"out";dest.mkdir()
            with sqlite3.connect(db) as c:
                c.executescript("""
CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
INSERT INTO pack_meta VALUES ('schema_version','3'),('pack_id','GJ'),('pack_name','Gujarat'),('pack_version','7');
INSERT INTO place VALUES (1,'Gujarat','administrative_boundary','4',NULL,NULL,'Gujarat','IN-GJ',21,72);
INSERT INTO place VALUES (2,'Village','locality',NULL,'Old','Old District','Gujarat','IN-GJ',21,72);
INSERT INTO place_geometry VALUES (1,1,'20,71;22,71;22,73;20,73;20,71');
INSERT INTO place_geometry_rtree VALUES (1,20,22,71,73);
""")
                cur=c.execute("SELECT * FROM place WHERE id=2")
                r=dict(zip([x[0] for x in cur.description],cur.fetchone()))
            arc=d/"input.gz";gzip_deterministic(db,arc)
            entry={"id":"GJ","version":7,"sha256":sha256(arc),"compressedBytes":arc.stat().st_size,"uncompressedBytes":db.stat().st_size}
            new,qa=stage_one("GJ",arc,entry,{"version":6},{2:(r,{"name":"Indian locality","sub_district":"New","district":"New District"},["test"])},d,dest)
            self.assertEqual(new["version"],7)
            self.assertEqual(qa["removedRecords"],0)
            self.assertTrue(qa["allOtherRowsSchemaGeometryAndRTreeUnchanged"])
            self.assertEqual(qa["coordinateRegressions"][0]["winnerId"],2)
            self.assertIn("district: New District",qa["coordinateRegressions"][0]["after"])
            with sqlite3.connect(db) as a,sqlite3.connect(":memory:") as b:
                a.backup(b); b.execute("UPDATE place SET latitude=21.1 WHERE id=2")
                with self.assertRaises(ValueError):verify_logical(a,b,{},7)

if __name__=="__main__":unittest.main()
