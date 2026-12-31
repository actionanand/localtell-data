import contextlib
import pathlib
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from shapely.geometry import box, Point

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts" / "countries"))
import stage_india_priority_boundary as subject


class IndiaPriorityBoundaryTest(unittest.TestCase):
    def fixture(self, path):
        with contextlib.closing(sqlite3.connect(path)) as db:
            db.executescript("""
                CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
                CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,
                  admin_level TEXT,sub_district TEXT,district TEXT,state TEXT,state_code TEXT,
                  latitude REAL,longitude REAL);
                CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER NOT NULL,
                  geometry TEXT NOT NULL,FOREIGN KEY(place_id) REFERENCES place(id));
                CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
                INSERT INTO pack_meta VALUES('schema_version','3'),('pack_id','JK'),('pack_version','5');
                INSERT INTO place VALUES(4,'Region','administrative_boundary','4',NULL,NULL,'Region','IN-JK',1,1);
                INSERT INTO place VALUES(7,'Existing village','village',NULL,NULL,NULL,'Region','IN-JK',1,1);
                INSERT INTO place_geometry VALUES(9,4,'0,0;0,2;2,2;2,0;0,0');
                INSERT INTO place_geometry VALUES(10,7,'0.9,0.9;0.9,1.1;1.1,1.1;1.1,0.9;0.9,0.9');
                INSERT INTO place_geometry_rtree VALUES(9,0,2,0,2),(10,0.9,1.1,0.9,1.1);
            """)
            db.commit()

    def test_candidate_splits_territorial_and_locality_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, candidate = (pathlib.Path(tmp) / name for name in ("base.db","candidate.db"))
            self.fixture(base)
            with patch.object(subject,"WITNESSES",{"existing":(1,1,"JK"),"only claim":(3,3,"JK")}):
                report=subject.stage_candidate(base,candidate,{"id":"JK","version":5},box(0,0,4,4))
            self.assertEqual(report["unchangedPlaceRows"],2)
            self.assertEqual(report["witnesses"]["only claim"]["safeFutureResult"],"region-only-no-locality")
            self.assertEqual(report["witnesses"]["only claim"]["legacyNearestIfNoSettlementPolygon"]["name"],"Existing village")
            with contextlib.closing(sqlite3.connect(base)) as a, contextlib.closing(sqlite3.connect(candidate)) as b:
                self.assertEqual(subject.table(a,"place"),subject.table(b,"place"))
                self.assertFalse(subject.gate(a)[1].covers(Point(3,3)))
                self.assertTrue(subject.gate(b)[1].covers(Point(3,3)))
                self.assertEqual(subject.table(b,"locality_lookup_gate"),[(9,"0,0;0,2;2,2;2,0;0,0")])
                self.assertEqual(subject.table(a,"place_geometry")[1],subject.table(b,"place_geometry")[1])
                self.assertEqual(dict(b.execute("SELECT * FROM pack_meta"))["territorial_boundary_review_only"],"true")

    def test_reference_requires_exact_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=pathlib.Path(tmp)/"changed.geojsonl"
            f.write_text("{}")
            with self.assertRaisesRegex(ValueError,"Wrong SOI-derived"):
                subject.reference(f)

    def test_hole_preserved_for_schema_v3_simple_rings(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, candidate=(pathlib.Path(tmp)/name for name in ("base.db","candidate.db"))
            self.fixture(base)
            ref=box(0,0,4,4).difference(box(2.5,2.5,3,3))
            with patch.object(subject,"WITNESSES",{}):
                subject.stage_candidate(base,candidate,{"id":"JK","version":5},ref)
            with contextlib.closing(sqlite3.connect(candidate)) as db:
                rows,g,invalid=subject.gate(db)
                self.assertGreater(len(rows),1)
                self.assertFalse(invalid)
                self.assertFalse(g.covers(Point(2.75,2.75)))
                self.assertTrue(g.covers(Point(3.5,3.5)))
                self.assertLess(g.symmetric_difference(ref).area,1e-12)

    def test_gate_rejects_bad_manifest_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=pathlib.Path(tmp)/"base.db"
            self.fixture(base)
            with contextlib.closing(sqlite3.connect(base)) as db:
                with self.assertRaisesRegex(ValueError,"identity mismatch"):
                    subject.metadata(db,{"id":"JK","version":6})

if __name__=="__main__":
    unittest.main()
