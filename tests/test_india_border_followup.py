"""Regression coverage for the seven-state follow-up, including multi-ring gates."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from shapely.geometry import Point, box
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "countries"))
import stage_india_border_followup as subject
import test_india_priority_boundary as fixture


class IndiaBorderFollowupTest(unittest.TestCase):
    def test_exact_hole_and_island(self):
        ref = box(0,0,4,4).difference(box(1,1,2,2)).union(box(6,6,7,7))
        rings = subject.bounded_rings(ref)
        stored = unary_union([p for _,p in rings])
        self.assertLess(stored.symmetric_difference(ref).area, 1e-12)
        self.assertFalse(stored.covers(Point(1.5,1.5)))
        self.assertTrue(stored.covers(Point(6.5,6.5)))
        self.assertTrue(all(not p.interiors for _,p in rings))

    def test_oversized_ring_is_split_without_geometry_loss(self):
        ref = Point(2,2).buffer(1, quad_segs=128)
        with patch.object(subject, "MAX_RING", 2500):
            rings = subject.bounded_rings(ref)
        self.assertGreater(len(rings),1)
        self.assertTrue(all(len(r.encode()) < 2500 for r,_ in rings))
        self.assertLess(unary_union([p for _,p in rings]).symmetric_difference(ref).area, 1e-12)

    def test_original_multiple_rings_and_displaced_place_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, candidate = (Path(tmp)/n for n in ("base.db","candidate.db"))
            fixture.IndiaPriorityBoundaryTest.fixture(self, base)
            with closing(sqlite3.connect(base)) as db:
                db.execute("INSERT INTO place_geometry VALUES(11,4,'3,3;3,4;4,4;4,3;3,3')")
                db.execute("INSERT INTO place_geometry_rtree VALUES(11,3,4,3,4)")
                db.commit()
            ref = box(0,0,.8,2).union(box(3,3,5,5))
            with patch.object(subject, "CAPITAL_WITNESSES", {}):
                report = subject.stage(base,candidate,{"id":"JK","version":5},ref,{"JK":ref})
            self.assertEqual(report["originalGateRings"],2)
            self.assertEqual({v["placeId"] for v in report["newlyOutsideExistingRepresentatives"]},{4,7})
            with closing(sqlite3.connect(base)) as old, closing(sqlite3.connect(candidate)) as new:
                self.assertEqual(subject.table(old,"place"),subject.table(new,"place"))
                self.assertEqual(subject.table(new,"locality_lookup_gate"),[
                    (9,'0,0;0,2;2,2;2,0;0,0'),(11,'3,3;3,4;4,4;4,3;3,3')])
                self.assertEqual(dict(new.execute("SELECT * FROM pack_meta"))["territorial_boundary_review_only"],"true")
                self.assertLess(subject.gate(new)[1].symmetric_difference(ref).area,1e-12)

    def test_wrong_reference_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"bad.gz"; f.write_bytes(b"not the reviewed reference")
            with self.assertRaisesRegex(ValueError,"Wrong published review reference"):
                subject.reference(f)


if __name__ == "__main__":
    unittest.main()
