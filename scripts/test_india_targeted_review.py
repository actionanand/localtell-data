#!/usr/bin/env python3
"""Regression tests for safe formatting and evidence-only matching."""
import gzip
from pathlib import Path
import sqlite3
import tempfile
import unittest

from stage_india_targeted_formatting import clean_name, stage_one
from review_india_targeted_names_hierarchy import name_options, key, source_scope
from state_tools import gzip_deterministic, sha256


class TargetedTests(unittest.TestCase):
    def test_formatting_preserves_non_whitespace(self):
        self.assertEqual(clean_name("Pedda  Ruppapeta"),"Pedda Ruppapeta")
        self.assertEqual(clean_name("Umiya nagar\nSociety"),"Umiya nagar Society")
        self.assertEqual(clean_name("Moti Tibba\xa0"),"Moti Tibba")
        self.assertEqual(clean_name("Katti Vandlapalle  ef8g8j"),"Katti Vandlapalle ef8g8j")
        with self.assertRaises(ValueError):clean_name("Normal")

    def test_name_variants_are_queries_only(self):
        self.assertEqual(name_options({"name":"China Ravipadu"}),["China Ravipadu","Chinna Ravipadu"])
        self.assertEqual(name_options({"name":"Kodair 509102"}),["Kodair","Kodair 509102"])
        self.assertEqual(name_options({"name":"EMS COLONY  Ward 1"}),["EMS COLONY  Ward 1"])
        self.assertEqual(key("Jammu & Kashmir"),key("Jammu and Kashmir"))

    def test_level_alone_not_osm_scope(self):
        q={"packId":"PB","record":{"place_type":"village"},"flags":{"hierarchyReview":["settlement_has_admin_level"]}}
        self.assertFalse(source_scope(q,False))

    def test_stage_name_only_and_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp); db=d/"test.db"; dest=d/"out";dest.mkdir()
            with sqlite3.connect(db) as c:
                c.executescript("""
CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
INSERT INTO pack_meta VALUES ('schema_version','3'),('pack_id','GJ'),('pack_name','Gujarat'),('pack_version','7');
INSERT INTO place VALUES (1,'Gujarat','administrative_boundary','4',NULL,NULL,'Gujarat','IN-GJ',21,72);
INSERT INTO place VALUES (2,'Umiya nagar' || char(10) || 'Society','locality',NULL,'Kalol','Gandhinagar','Gujarat','IN-GJ',21,72);
INSERT INTO place_geometry VALUES (1,1,'20,71;22,71;22,73;20,73;20,71');
INSERT INTO place_geometry_rtree VALUES (1,20,22,71,73);
""")
                r=dict(zip(("id","name","place_type","admin_level","sub_district","district","state","state_code","latitude","longitude"),c.execute("SELECT * FROM place WHERE id=2").fetchone()))
            arc=d/"input.gz";gzip_deterministic(db,arc)
            entry={"id":"GJ","version":7,"sha256":sha256(arc),"compressedBytes":arc.stat().st_size,"uncompressedBytes":db.stat().st_size}
            new,qa=stage_one("GJ",arc,entry,{"version":6},{2:(r,"Umiya nagar Society")},d,dest)
            self.assertEqual(new["version"],7)
            self.assertTrue(qa["allOtherRowsSchemaGeometryAndRTreeUnchanged"])
            self.assertEqual(qa["coordinateRegressions"][0]["winnerId"],2)


if __name__=="__main__":unittest.main()
