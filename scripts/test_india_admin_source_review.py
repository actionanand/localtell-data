#!/usr/bin/env python3
"""Synthetic tests of source matching and read-only targeted polygon evidence."""
import sqlite3
import unittest

from review_india_admin_source_ways import classify_sources, inspect, impacts, query_for
from build_geographic_pack import close_ring, simplify_ring, format_geometry


def source(coords, ident=1, closed=False):
    nodes=list(range(10,10+len(coords)))
    if closed: nodes[-1]=nodes[0]
    return {"type":"way","id":ident,"tags":{"name":"Test border"},
            "nodes":nodes,"geometry":[{"lat":y,"lon":x} for y,x in coords]}


class SourceReviewTest(unittest.TestCase):
    def test_exact_and_simplified_open_match(self):
        coords=[(0,0),(0,0.5),(0,1),(1,1),(1,0)]
        raw=format_geometry(close_ring(coords))
        simplified=format_geometry(simplify_ring(coords,0.00015))
        self.assertNotEqual(raw,simplified)
        for ring in (raw,simplified):
            m=classify_sources({"name":"Test border"},{1:ring},[source(coords)])
            self.assertTrue(m["allOwnedRingsUniqueOpenSourceMatches"])
        self.assertFalse(classify_sources({"name":"Other"},{1:raw},[source(coords)])[
            "allOwnedRingsUniqueOpenSourceMatches"])

    def test_ambiguous_closed_and_incomplete(self):
        coords=[(0,0),(0,1),(1,1),(1,0)]
        raw=format_geometry(close_ring(coords)); record={"name":"Test border"}
        closed=source(coords+[coords[0]],ident=2,closed=True)
        incomplete=source(coords); incomplete["geometry"].pop()
        for elems in ([closed],[incomplete],[source(coords),closed],[source(coords),source(coords,ident=2)]):
            self.assertFalse(classify_sources(record,{1:raw},elems)["allOwnedRingsUniqueOpenSourceMatches"])
        self.assertFalse(classify_sources(record,{1:raw,2:raw+";"},[source(coords)])[
            "allOwnedRingsUniqueOpenSourceMatches"])

    def test_read_only_impact(self):
        conn=sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript("""
        CREATE TABLE pack_meta(key TEXT,value TEXT);
        INSERT INTO pack_meta VALUES ('pack_id','HP'),('pack_version','4'),('schema_version','3');
        CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,
            sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
        CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER,geometry TEXT);
        CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
        INSERT INTO place VALUES (1,'Test border','administrative_boundary','5',NULL,NULL,'Test','IN-HP',0.5,0.5),
            (2,'Test village','village',NULL,NULL,'Genuine','Test','IN-HP',0.5,0.5),
            (3,'Genuine','administrative_boundary','5',NULL,'Genuine','Test','IN-HP',0.5,0.5);
        """)
        coords=[(0,0),(0,1),(1,1),(1,0)]; raw=format_geometry(close_ring(coords))
        conn.executemany("INSERT INTO place_geometry VALUES (?,?,?)",[(1,1,raw),(2,3,raw)])
        conn.executemany("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",[(1,0,1,0,1),(2,0,1,0,1)])
        record={"id":1,"name":"Test border","place_type":"administrative_boundary","admin_level":"5",
                "sub_district":None,"district":None,"state":"Test","state_code":"IN-HP","latitude":0.5,"longitude":0.5}
        candidate={"record":record,"reason":"boundary_descriptor","geometryEvidence":[{"geometryId":1}]}
        before=list(conn.iterdump())
        items,records,owned,geoms=inspect(conn,"HP",{"version":4},[candidate])
        self.assertEqual(items[0]["containedSettlementIds"],[2])
        self.assertIn('way["name"="Test border"]',query_for(items))
        items[0]["sourceEvidence"]=classify_sources(record,owned[1],[source(coords)])
        result=impacts(conn,records,geoms,items)
        self.assertEqual([x["id"] for x in result[0]["withoutExactOpenWayCandidates"]],[3])
        self.assertEqual(before,list(conn.iterdump()))


if __name__=="__main__":
    unittest.main()
