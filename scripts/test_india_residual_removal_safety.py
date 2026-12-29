#!/usr/bin/env python3
"""Focused classification and geometry safety tests."""
import importlib.util
import unittest

from review_india_residual_removal_safety import category, in_box, parity_area, relation_preview
from test_locality_lookup import contains

SHAPELY=importlib.util.find_spec("shapely") is not None


def item(place_type,level,exact=True,relations=()):
    return {"record":{"place_type":place_type,"admin_level":level},
            "sourceEvidence":{"allOwnedRingsUniqueOpenSourceMatches":exact,"exactNameRelations":list(relations)}}


class Classification(unittest.TestCase):
    def test_state_gate_is_not_low_risk_admin(self):
        self.assertEqual(category(item("administrative_boundary","4")),"state_gate")
    def test_settlement_is_not_admin_deletion(self):
        self.assertEqual(category(item("village",None)),"settlement")
    def test_no_open_match_or_missing_source_is_unconfirmed(self):
        self.assertEqual(category(item("administrative_boundary","6",False)),"unconfirmed")
        self.assertEqual(category({"record":{}}),"unconfirmed")
    def test_matching_relation_changes_category(self):
        self.assertEqual(category(item("administrative_boundary","5",relations=[{"osmId":1}])),"lower_admin_with_relation")
        self.assertEqual(category(item("administrative_boundary","6")),"lower_admin_no_same_name_relation")
    def test_bbox_includes_edges(self):
        self.assertTrue(in_box(1,2,(1,2,3,4)))
        self.assertFalse(in_box(1,1.99,(1,2,3,4)))


@unittest.skipUnless(SHAPELY,"Shapely required for geometry checks")
class Geometry(unittest.TestCase):
    def test_crossed_ring_even_odd_area(self):
        from shapely.geometry import Point
        ring=[(0,0),(2,2),(2,0),(0,2),(0,0)]
        g=parity_area(ring)
        self.assertTrue(g.is_valid)
        self.assertAlmostEqual(g.area,2.0)
        for y,x in [(0.25,1),(1.75,1),(1,0.25),(1,1.75)]:
            self.assertEqual(g.contains(Point(x,y)),contains(ring,y,x))
    def test_incomplete_relation_is_not_assembled(self):
        d={"elements":[{"type":"relation","id":7,"members":[
            {"type":"way","ref":1,"role":"outer"},{"type":"way","ref":2,"role":"outer"}]},
            {"type":"way","id":1,"nodes":[10,11],"geometry":[{"lat":0,"lon":0},{"lat":1,"lon":1}]}]}
        v=relation_preview(d,7)
        self.assertFalse(v["allMemberChainsAssembled"])
        self.assertEqual(v["missingWayIds"],[2])
    def test_closed_relation_member_is_valid(self):
        d={"elements":[{"type":"relation","id":7,"members":[{"type":"way","ref":1,"role":"outer"}]},
            {"type":"way","id":1,"nodes":[10,11,12,13,10],"geometry":[
                {"lat":0,"lon":0},{"lat":1,"lon":0},{"lat":1,"lon":1},{"lat":0,"lon":1},{"lat":0,"lon":0}]}]}
        v=relation_preview(d,7)
        self.assertTrue(v["allMemberChainsAssembled"])
        self.assertTrue(v["outerRings"][0]["valid"])


if __name__=="__main__": unittest.main()
