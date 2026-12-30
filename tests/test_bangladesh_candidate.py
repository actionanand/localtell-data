"""Focused fail-closed candidate geometry and identity-bound naming regressions."""
import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts/countries"))
from stage_bangladesh_candidate import (select_name, encoded_rings, masked_hierarchy,
                                       canonical_sha, IDENTITIES_SHA, DECISIONS_SHA, native_bengali)

ROWS=json.loads((ROOT/"documentation/reviews/bangladesh-name-decisions.json").read_text(encoding="utf-8"))
BY_ID={r["identity"]:r for r in ROWS["decisions"]}

def feature(entry):
    kind,oid=entry["identity"].split(":")
    return {"osm_type":kind,"osm_id":int(oid),"name":entry["originalName"],"name_source":"unresolved",
            "place_type":entry["placeType"],"point":entry["point"],"name_candidates":{entry["sourceTag"]:entry["sourceValue"]}}


class BangladeshCandidateNames(unittest.TestCase):
    def test_review_inputs_are_pinned(self):
        ids=json.loads((ROOT/"documentation/reviews/bangladesh-boundary-identities.json").read_text(encoding="utf-8"))
        self.assertEqual(IDENTITIES_SHA,canonical_sha(ids))
        self.assertEqual(DECISIONS_SHA,canonical_sha(ROWS))
        self.assertEqual(308,len(BY_ID))

    def test_select_all_exact_source_labels(self):
        for row in ROWS["decisions"]:
            name=select_name(feature(row),row,row["packId"],row["districtCode"])
            self.assertEqual(row["displayName"],name)

    def test_keep_complete_native_qualifier(self):
        row=BY_ID["way:1427478214"]
        self.assertEqual("লকনাহাড় খাড়িপাড়া",select_name(feature(row),row,row["packId"],row["districtCode"]))
        wrong=copy.deepcopy(row)
        wrong["displayName"]="খাড়িপাড়া"
        with self.assertRaisesRegex(ValueError,"invalid source naming"):
            select_name(feature(row),wrong,row["packId"],row["districtCode"])

    def test_ambiguous_latin_variant_keeps_native(self):
        row=BY_ID["node:3980091337"]
        self.assertTrue(native_bengali(select_name(feature(row),row,row["packId"],row["districtCode"])))

    def test_exact_source_number_not_invented_ward(self):
        row=BY_ID["node:5647961208"]
        self.assertEqual("32",select_name(feature(row),row,row["packId"],row["districtCode"]))
        wrong=copy.deepcopy(row);wrong["displayName"]="Ward 32"
        with self.assertRaisesRegex(ValueError,"absent from source"):
            select_name(feature(row),wrong,row["packId"],row["districtCode"])

    def test_reject_wrong_identity_coordinates_or_district(self):
        row=BY_ID["node:3601734718"]
        for mutation in ({"osm_id":1},{"point":[0,0]},{"name":"Modified"},{"name_candidates":{}}):
            src=feature(row);src.update(mutation)
            with self.assertRaises(ValueError):
                select_name(src,row,row["packId"],row["districtCode"])
        with self.assertRaisesRegex(ValueError,"identity drift"):
            select_name(feature(row),row,row["packId"],"BD-99")


@unittest.skipUnless(importlib.util.find_spec("shapely"),"optional review geometry dependency")
class BangladeshCandidateGeometry(unittest.TestCase):
    def test_clearance_preserves_partition_and_immutable_india(self):
        from shapely.geometry import box
        from shapely.ops import unary_union
        p={"P":box(0,0,2,1)}
        d={"D1":box(0,0,1,1),"D2":box(1,0,2,1)}
        india={"I":box(1.9,-.1,2.1,1.1)}
        original=india["I"].wkb
        p2,d2,stats=masked_hierarchy(p,d,{"D1":"P","D2":"P"},india)
        self.assertEqual(original,india["I"].wkb)
        self.assertEqual(0,p2["P"][1].intersection(india["I"]).area)
        self.assertTrue(unary_union([v[1] for v in d2.values()]).equals(p2["P"][1]))
        self.assertEqual(0,d2["D1"][1].intersection(d2["D2"][1]).area)
        self.assertGreater(stats["P"]["removedKm2"],0)
        self.assertEqual(2,p["P"].area)

    def test_unsupported_hole_is_rejected(self):
        from shapely.geometry import box
        donut=box(0,0,3,3).difference(box(1,1,2,2))
        with self.assertRaisesRegex(ValueError,"unsupported hole"):
            encoded_rings(donut,"test")

    def test_roundtrip_uses_actual_seven_decimal_encoding(self):
        from shapely.geometry import box
        p=box(0.000000023,0.000000022,1.000000021,1.000000025)
        rings,encoded=encoded_rings(p,"test")
        self.assertEqual((0,0,1,1),encoded.bounds)
        self.assertEqual(1,len(rings))


if __name__=="__main__":
    unittest.main()
