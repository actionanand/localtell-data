#!/usr/bin/env python3
"""Regression guards for special residual topology stage."""
import sqlite3
import unittest
from stage_india_residual_special_topology import LA, REPAIR, HOLD, apply, parity_parts, same_area
from test_locality_lookup import contains, parse_ring
try:
    import shapely
except ImportError:
    shapely=None


class ScopeTests(unittest.TestCase):
    def test_distinct_scope(self):
        plans={(k,i) for k,v in REPAIR.items() for i in v}
        historical={("LA",i) for i in LA}
        self.assertEqual((len(plans),len(historical),len(HOLD)),(12,6,5))
        self.assertEqual(len(plans|historical|set(HOLD)),23)
        self.assertFalse(("GJ",3605) in plans)
        self.assertEqual(sum(i in (1194,3756,7944,101,36427) for _,i in plans),5)

    def test_unapproved_settlement_deletion_rejected(self):
        before=sqlite3.connect(":memory:");after=sqlite3.connect(":memory:")
        before.execute("CREATE TABLE place(id INTEGER PRIMARY KEY,name,place_type,admin_level,sub_district,district,state,state_code,latitude,longitude)")
        before.execute("CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id,geometry)")
        before.execute("INSERT INTO place VALUES(1251,'Village','village',NULL,NULL,'Kargil','Ladakh','IN-LA',34,76)")
        before.execute("INSERT INTO place_geometry VALUES(16,1251,'0,0;0,1;1,0;0,0')")
        with self.assertRaises(ValueError):apply(before,after,{}, {1251:16},4,5)
        before.close();after.close()


    def test_repair_keeps_owner_and_unrelated_rows(self):
        from stage_uttarakhand_final_names import rows, table
        before=sqlite3.connect(":memory:");after=sqlite3.connect(":memory:")
        self.addCleanup(before.close);self.addCleanup(after.close)
        before.executescript("""
            CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
            INSERT INTO pack_meta VALUES ('pack_version','5');
            CREATE TABLE place(id INTEGER PRIMARY KEY,name,place_type,admin_level,sub_district,district,state,state_code,latitude,longitude);
            CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry);
            CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
            INSERT INTO place VALUES (1194,'Goa','administrative_boundary','4',NULL,NULL,'Goa','IN-GA',15,73),
                (1,'Village','village',NULL,NULL,'Goa','Goa','IN-GA',15,73);
            INSERT INTO place_geometry VALUES (40,1194,'0,0;1,1;0,1;1,0;0,0'),
                (50,1,'0,0;0,1;1,0;0,0');
            INSERT INTO place_geometry_rtree VALUES (40,0,1,0,1),(50,0,1,0,1);
        """)
        before.backup(after)
        mapping=apply(before,after,{40:(1194,['0,0;0.5,0.5;1,0;0,0','0,1;0.5,0.5;1,1;0,1'])},{},5,6)
        self.assertEqual(mapping,{40:[40,51]})
        self.assertEqual(rows(before),rows(after))
        self.assertEqual(table(after,"place_geometry")[1],table(before,"place_geometry")[1])
        self.assertEqual(table(after,"pack_meta"),[("pack_version","6")])


@unittest.skipUnless(shapely,"Shapely required")
class TopologyTests(unittest.TestCase):
    def test_bowtie_splits_without_gaining_or_losing_interior(self):
        ring=[(20,70),(21,71),(20,71),(21,70),(20,70)]
        raws,ev=parity_parts(ring)
        self.assertEqual(ev["components"],2)
        self.assertEqual((ev["removedAreaKm2"],ev["addedAreaKm2"]),(0.,0.))
        for i in range(1,20):
            for j in range(1,20):
                y,x=20+i/21,70+j/22
                self.assertEqual(contains(ring,y,x),any(contains(parse_ring(r),y,x) for r in raws))

    def test_hole_is_not_filled(self):
        # A self-touching closed walk around a courtyard, connected to outer
        # perimeter by a retraced bridge. Its parity has a hole.
        ring=[(20,70),(20,74),(24,74),(24,70),(20,70),
              (21,71),(21,73),(23,73),(23,71),(21,71),(20,70)]
        raws,ev=parity_parts(ring)
        self.assertEqual(ev["oldParityHoleCount"],1)
        self.assertFalse(any(contains(parse_ring(r),22,72) for r in raws))
        self.assertTrue(any(contains(parse_ring(r),20.5,70.5) for r in raws))

    def test_valid_ring_not_touched(self):
        with self.assertRaises(ValueError):parity_parts([(20,70),(20,71),(21,70),(20,70)])

    def test_area_gain_rejected(self):
        from shapely.geometry import box
        with self.assertRaises(ValueError):same_area(box(70,20,71,21),box(70,20,71.01,21))


if __name__=="__main__":unittest.main()
