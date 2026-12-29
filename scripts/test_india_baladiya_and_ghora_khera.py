#!/usr/bin/env python3
import sqlite3
import importlib.util
from types import SimpleNamespace
import unittest
from collections import defaultdict
from review_india_baladiya_and_ghora_khera import name_variant,review_baladiya,priority_key
from build_geographic_pack import bbox
from stage_uttarakhand_final_names import rows
from test_locality_lookup import parse_ring

class DiagnosticsTests(unittest.TestCase):
    def test_name_variants(self):
        for n in ("Ghorakhera Ka Pura","Ghora Khera Ka Pura","Ghora Khera","Ghoda Khera","Gorya Khera","घोड़ा खेड़ा"):
            self.assertTrue(name_variant(n),n)
        self.assertFalse(name_variant("Semlihat"))

    @unittest.skipUnless(importlib.util.find_spec("shapely") and importlib.util.find_spec("pyproj"),"Requires Shapely and pyproj")
    def test_overlap_inversion_and_unchanged_source(self):
        conn=sqlite3.connect(":memory:");self.addCleanup(conn.close)
        conn.executescript("""
          CREATE TABLE place(id INTEGER PRIMARY KEY,name,place_type,admin_level,sub_district,district,state,state_code,latitude,longitude);
          CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
          CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
        """)
        conn.executemany("INSERT INTO place VALUES (?,?,?,?,?,?,?,?,?,?)",[
          (1,"Gujarat","administrative_boundary","4",None,None,"Gujarat","IN-GJ",.5,.5),
          (3605,"બળધિયા (Baladiya)","village",None,"Bhuj","Kutch","Gujarat","IN-GJ",.1,.8),
          (2,"Other village","village",None,"Bhuj","Kutch","Gujarat","IN-GJ",.25,.3)])
        entries=[(1,1,"-1,-1;2,-1;2,2;-1,2;-1,-1"),
             (121,3605,"0,0;1,1;0,1;1,0;0,0"),(122,2,"0,0;0.8,0;0.8,0.9;0,0.9;0,0")]
        conn.executemany("INSERT INTO place_geometry VALUES (?,?,?)",entries)
        conn.executemany("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",[(g,*bbox(parse_ring(raw))) for g,_,raw in entries]);conn.commit()
        raw=defaultdict(dict);rings={}
        for g,i,s in entries:raw[i][g]=s;rings[g]=(i,parse_ring(s))
        p=SimpleNamespace(conn=conn,rows=rows(conn),raw=raw,rings=rings,code="GJ",
           rtree={r[0]:r[1:] for r in conn.execute("SELECT * FROM place_geometry_rtree")})
        result=review_baladiya(p)
        self.assertEqual(result["positiveAreaOverlapCount"],1)
        self.assertGreater(result["relativeRankInversionCount"],0)
        self.assertGreater(result["lookupWinnerChangeCount"],0)
        self.assertFalse(result["authorizedReplacement"])
        self.assertEqual(conn.execute("SELECT * FROM place_geometry ORDER BY id").fetchall(),entries)
        # Re-run the same diagnostic against an actual supplied DB, not
        # only a simulated preview. The source remains unchanged.
        from stage_india_residual_numeric_topology import parts
        staged=sqlite3.connect(":memory:");self.addCleanup(staged.close);conn.backup(staged)
        raws,_=parts(rings[121][1])
        with staged:
            staged.execute("DELETE FROM place_geometry_rtree WHERE id=121")
            for i,raw_part in enumerate(raws):
                gid=121 if i==0 else 122+i
                if i==0:staged.execute("UPDATE place_geometry SET geometry=? WHERE id=121",(raw_part,))
                else:staged.execute("INSERT INTO place_geometry VALUES (?,?,?)",(gid,3605,raw_part))
                staged.execute("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",(gid,*bbox(parse_ring(raw_part))))
        self.assertEqual(review_baladiya(p,staged=staged),result)
        self.assertEqual(conn.execute("SELECT * FROM place_geometry ORDER BY id").fetchall(),entries)


if __name__=="__main__":unittest.main()
