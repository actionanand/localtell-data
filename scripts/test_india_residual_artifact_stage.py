#!/usr/bin/env python3
"""Guard the reviewed removal set and refuse incomplete relation geometry."""
import copy
import unittest

from stage_india_verified_residual_admin_artifacts import approved, REMOVE, CONTROLS
from review_india_residual_relation_and_gate_details import relation_rings


def fixture():
    i,(gid,wid)=next(iter(REMOVE["KL"].items()))
    record={"id":i,"name":"Test Ward","place_type":"administrative_boundary","admin_level":"6"}
    t={"placeId":i,"record":record,"geometryEvidence":[{"geometryId":gid,"screenedInvalid":True,"polygonValid":False}],
       "sourceEvidence":{"allOwnedRingsUniqueOpenSourceMatches":True,"uniqueExactOpenSourceGeometryIds":[gid],
                         "exactNameRelations":[],"ringMatches":{str(gid):[{"osmId":wid,"openGeometry":True,
                            "completeGeometry":True,"tags":{"boundary":"administrative","admin_level":"6"}}]}}}
    v={"packId":"KL","record":record,"containedSettlements":[],"possibleHierarchyCoverageLoss":[],
       "assignedSettlements":[],"relationCandidates":[]}
    return {"packs":[{"packId":"KL","candidateOwners":[t]}]}, {"otherOpenWayReviews":[v]}


class Stage(unittest.TestCase):
    def test_every_target_pack_has_interior_control(self):
        self.assertEqual(set(CONTROLS),set(REMOVE))
        self.assertEqual(CONTROLS["MH"],(19.0760,72.8777))
        self.assertEqual(CONTROLS["KL"],(8.5241,76.9366))
    def test_approved_exact_lower_level(self):
        r,s=fixture()
        self.assertEqual(set(approved(r,s,"KL")[1]),set(REMOVE["KL"]))
    def test_state_and_settlement_blocked(self):
        for kind,level in (("administrative_boundary","4"),("village",None)):
            r,s=fixture()
            r["packs"][0]["candidateOwners"][0]["record"].update(place_type=kind,admin_level=level)
            with self.assertRaises(ValueError): approved(r,s,"KL")
    def test_containment_and_relation_blocked(self):
        for field in ("containedSettlements","possibleHierarchyCoverageLoss","relationCandidates"):
            r,s=fixture()
            s["otherOpenWayReviews"][0][field]=[{"id":7}]
            with self.assertRaises(ValueError): approved(r,s,"KL")
    def test_reject_incomplete_relation(self):
        data={"elements":[{"type":"relation","id":1,"members":[{"type":"way","ref":8,"role":"outer"}]}]}
        with self.assertRaises(ValueError): relation_rings(data,1)
    def test_reject_interior_holes_or_nested_relation(self):
        for member in ({"type":"way","ref":8,"role":"inner"},{"type":"relation","ref":3,"role":"outer"}):
            data={"elements":[{"type":"relation","id":1,"members":[member]}]}
            with self.assertRaises(ValueError): relation_rings(data,1)
    def test_complete_source_way(self):
        data={"elements":[{"type":"relation","id":1,"members":[{"type":"way","ref":8,"role":"outer"}]},
            {"type":"way","id":8,"nodes":[11,12,13,11],"geometry":[
                {"lat":0,"lon":0},{"lat":1,"lon":0},{"lat":0,"lon":1},{"lat":0,"lon":0}]}]}
        rel,refs,rings=relation_rings(data,1)
        self.assertEqual(refs,[8]); self.assertEqual(len(rings),1)
        self.assertEqual(rings[0][0],rings[0][-1])


if __name__=="__main__": unittest.main()
