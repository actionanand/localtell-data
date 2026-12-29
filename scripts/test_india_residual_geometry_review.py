#!/usr/bin/env python3
"""Guard read-only residual geometry and duplicate evidence."""
import sqlite3
import unittest

from review_india_residual_geometry import (
    duplicate_evidence, geometry_evidence, inspect_pack, GEOMETRY,
    DUPLICATES, ROLES, shapely)
from stage_uttarakhand_final_names import rows


class ResidualReviewTest(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
        CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
        INSERT INTO pack_meta VALUES ('pack_id','TN'),('pack_version','6'),('schema_version','3');
        CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,
            sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
        CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
        CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
        INSERT INTO place VALUES
          (1,'First','village',NULL,'A','B','Tamil Nadu','IN-TN',0.5,0.5),
          (2,'First','village',NULL,'A','B','Tamil Nadu','IN-TN',0.5,0.5),
          (3,'Different','village',NULL,'A','B','Tamil Nadu','IN-TN',0.5,0.5);
        """)
        self.records=rows(self.db)
        self.group={"records":[self.records[1],self.records[2]]}

    def test_identical_and_distinct_points(self):
        e=duplicate_evidence(self.group,self.records,{}, {})
        self.assertTrue(e["identicalStoredRepresentation"])
        self.assertEqual(1,e["lowestIdForPossibleRetention"])
        e=duplicate_evidence({"records":[self.records[1],self.records[3]]},self.records,{}, {})
        self.assertFalse(e["identicalStoredRepresentation"])
        self.assertIsNone(e["lowestIdForPossibleRetention"])

    def test_equal_place_fields_but_different_polygon_or_index(self):
        b=(0,1,0,1)
        a="0,0;0,1;1,1;1,0;0,0"
        other="0,0;0,1;1,0;0,0"
        for owned,index,expected in [
            ({1:{1:a},2:{2:a}},{1:b,2:b},True),
            ({1:{1:a},2:{2:other}},{1:b,2:b},False),
            ({1:{1:a}},{1:b},False),
            ({1:{1:a},2:{2:a}},{1:b,2:(0,2,0,1)},False),
        ]:
            result=duplicate_evidence(self.group,self.records,owned,index)
            self.assertTrue(result["placeFieldsEqualExceptId"])
            self.assertEqual(expected,result["identicalStoredRepresentation"])

    def test_stale_row_rejected(self):
        changed=dict(self.records[2],name="Changed")
        with self.assertRaises(ValueError):
            duplicate_evidence({"records":[self.records[1],changed]},self.records,{},{})

    def test_pinned_scope_counts(self):
        self.assertEqual(75,sum(v[0] for v in GEOMETRY.values()))
        self.assertEqual(55,sum(v[0] for v in DUPLICATES.values()))
        self.assertEqual(9,sum(map(len,ROLES.values())))
        self.assertEqual(22,len(set(GEOMETRY)|set(DUPLICATES)|set(ROLES)))

    @unittest.skipUnless(shapely is not None and hasattr(shapely,"make_valid"),"Shapely 2.x not installed")
    def test_invalid_polygon_preview_and_read_only_inspection(self):
        bowtie="0,0;1,1;0,1;1,0;0,0"
        self.db.execute("INSERT INTO place_geometry VALUES (1,1,?)",(bowtie,))
        self.db.execute("INSERT INTO place_geometry_rtree VALUES (1,0,1,0,1)")
        self.db.commit()
        before=list(self.db.iterdump())
        result=geometry_evidence(1,bowtie,self.records[1],(0,1,0,1),True)
        self.assertFalse(result["polygonValid"])
        self.assertEqual(2,result["makeValidPreview"]["polygonParts"])
        self.assertTrue(result["makeValidPreview"]["allQuantizedExteriorsValid"])
        with self.assertRaises(ValueError):
            geometry_evidence(1,bowtie,self.records[1],(0,1,0,1),False)
        candidates,groups,_=inspect_pack(self.db,"TN",{"version":6},
            {"records":3,"geometryRows":1},[{"geometryId":1,"placeId":1}], [self.group],set())
        self.assertEqual([1],[x["placeId"] for x in candidates])
        self.assertFalse(groups[0]["identicalStoredRepresentation"])
        self.assertEqual(before,list(self.db.iterdump()))
        with self.assertRaises(ValueError):
            inspect_pack(self.db,"TN",{"version":6},{"records":3,"geometryRows":1},
                         [{"geometryId":1,"placeId":2}],[],set())


if __name__=="__main__":
    unittest.main()
