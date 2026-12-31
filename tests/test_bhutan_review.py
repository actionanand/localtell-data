import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts/countries"))
from country_tools import load_country
from stage_bhutan_review import INPUT_SHA, canonical_sha, mask_extents, repair_way, reviewed_name

INPUTS=json.loads((ROOT/"documentation/reviews/bhutan-reviewed-inputs.json").read_text(encoding="utf-8"))


class BhutanReviewTest(unittest.TestCase):
    def test_input_binding_and_draft_guard(self):
        self.assertEqual(canonical_sha(INPUTS),INPUT_SHA)
        self.assertEqual(len(INPUTS["districts"]),20)
        config=ROOT/"config/countries/bhutan.json"
        self.assertEqual(load_country(config,allow_draft=True)["status"],"draft")
        with self.assertRaisesRegex(ValueError,"draft country"):
            load_country(config)

    def test_exact_missing_way_repair(self):
        evidence=INPUTS["chukhaRepair"]
        seen={n["id"]:(n["lat"],n["lon"],n["version"]) for n in evidence["nodes"]}
        ways={}
        repair_way(ways,seen,evidence)
        self.assertEqual(ways[evidence["way"]["id"]],[seen[r][:2] for r in evidence["way"]["refs"]])
        with self.assertRaisesRegex(ValueError,"drift"):
            repair_way(ways,seen,evidence)
        with self.assertRaisesRegex(ValueError,"drift"):
            repair_way({}, {},evidence)
        with self.assertRaisesRegex(ValueError,"drift"):
            repair_way({},seen,evidence,True)

    def test_review_name_preserves_native_and_rejects_wrong_identity(self):
        for decision in INPUTS["nameDecisions"]:
            kind,osm_id=decision["identity"].split(":")
            feature={"osm_type":kind,"osm_id":int(osm_id),"name":decision["name"],
                     "name_candidates":decision["sourceNames"],"place_type":decision["placeType"],
                     "name_source":"unresolved","point":decision["point"]}
            code=decision["packIds"][0]
            display=reviewed_name(feature,decision,code)
            self.assertTrue(display.endswith(" ("+decision["name"]+")"))
            with self.assertRaisesRegex(ValueError,"identity drift"):
                reviewed_name(feature,decision,"BT-99")
            with self.assertRaisesRegex(ValueError,"identity drift"):
                reviewed_name(dict(feature,name="altered"),decision,code)

    def test_mask_serialization_avoids_india_and_preserves_input(self):
        try:
            from shapely.geometry import box
        except ImportError:
            self.skipTest("Shapely needed")
        original=box(90,27,90.01,27.01)
        india=box(90.00999,27,90.02,27.01)
        result,changes=mask_extents({"BT-01":original},{"IN":india})
        self.assertEqual(result["BT-01"][1].intersection(india).area,0)
        self.assertGreater(original.intersection(india).area,0)
        self.assertGreater(changes["BT-01"]["removedKm2"],0)


if __name__=="__main__":
    unittest.main()
