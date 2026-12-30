import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from tamil_name_policy import valid_name, translate_qualifiers, render_qualified_native
from east_india_transliteration import render as east
from west_india_transliteration import render as west
from tamil_transliteration import TamilTransliterator
from stage_india_tamil_revision import revise, corrections_for, EVIDENCE
from stage_tamil_pilot import read_json, embedded_name


class TamilQualifierTest(unittest.TestCase):
    def test_directions_and_qualifiers(self):
        self.assertEqual(render_qualified_native("நல்லூர் (East)"), "நல்லூர் (கிழக்கு)")
        self.assertEqual(embedded_name("நல்லூர் (East)"), "நல்லூர் (கிழக்கு)")
        self.assertEqual(TamilTransliterator([]).render("நல்லூர் (East)")[0], "நல்லூர் (கிழக்கு)")
        for raw, expected in (("Rekula (New)", "ரேகுலா (புதிய)"),
                              ("Rekula (Old)", "ரேகுலா (பழைய)")):
            self.assertEqual(east(raw, "OD", "ta")[0], expected)
        self.assertEqual(west("ગુહાર નાની (Ghuar Nani 2)", "GJ", "ta")[0], "குஹார் நாநீ (2)")

    def test_contextual_roman_numeral(self):
        self.assertEqual(west("Taloja Phase-II", "MH", "ta")[0], "தலோஜா கட்டம் 2")
        self.assertEqual(translate_qualifiers("Perumapalayam III ward", "பெருமாபாளையம் ஐ.ஐ.ஐ. வர்ட்"),
                         "பெருமாபாளையம் 3ஆம் வார்டு")
        self.assertEqual(translate_qualifiers("IFFCO Colony", "ஐ.எஃப்.எஃப்.சி.ஓ காலனி"),
                         "ஐ.எஃப்.எஃப்.சி.ஓ காலனி")

    def test_unicode_boundary_and_honest_tamil(self):
        self.assertEqual(translate_qualifiers("Partāpur", "பர்த்"), "பர்த்")
        self.assertEqual(translate_qualifiers("Newāda", "நேவ்"), "நேவ்")
        self.assertEqual(translate_qualifiers("New Panvel", "நேவ் பன்வேல்"), "புதிய பன்வேல்")
        self.assertIsNone(valid_name("நல்லூர் (East)"))
        self.assertIsNone(valid_name("வாணி்ப்புத்தூர்"))
        self.assertEqual(valid_name("வாணிப்புத்தூர்"), "வாணிப்புத்தூர்")

    def test_revision_exact_binding_and_provenance(self):
        evidence = read_json(EVIDENCE)
        corrections = corrections_for(evidence)
        key = ("TN", 1509, "name")
        correction = corrections[key]
        rows = {1509: dict(name=correction["canonical"], state="", district="", sub_district="")}
        before = [(1509, "name", correction["before"], correction["beforeProvenance"])]
        after, changes = revise("TN", rows, before, {key: correction})
        self.assertEqual(after, [(1509, "name", correction["after"], "reviewed_transliteration")])
        self.assertEqual(len(changes), 1)
        with self.assertRaisesRegex(ValueError, "drift"):
            revise("TN", rows, [(1509, "name", "நல்லூர்", correction["beforeProvenance"])], {key: correction})
        with self.assertRaisesRegex(ValueError, "unmatched"):
            revise("TN", {}, [], {key: correction})
        self.assertEqual(len(corrections), 162)
        self.assertEqual(len(evidence["easternExpectedCorrections"]), 107)


if __name__ == "__main__":
    unittest.main()
