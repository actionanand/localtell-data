"""Complete regional Tamil sidecars, exact evidence and provenance regression tests."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from stage_south_india_tamil import RegionalRenderer, complete, southern_name, read_evidence, PACKS
from stage_tamil_pilot import tamil_name
from collect_tamil_pilot_evidence import match_pack
from test_tamil_pilot import village, node


class SouthernTamilTest(unittest.TestCase):
    def test_reviewed_regional_spellings(self):
        for code, source, name in (
            ("KL", "Kochi", "கொச்சி"),
            ("KA", "Bengaluru", "பெங்களூரு"),
            ("KA", "Whitefield", "வைட்ஃபீல்ட்"),
            ("AP", "Vijayawada", "விஜயவாடா"),
            ("TS", "Hyderabad", "ஹைதராபாத்"),
            ("LD", "Kavaratti", "கவரத்தி"),
        ):
            with self.subTest(code=code, source=source):
                self.assertEqual((name, "reviewed_regional_spelling"), RegionalRenderer(code).render(source))

    def test_numeric_short_bilingual_and_alias(self):
        renderer = RegionalRenderer("KL")
        self.assertEqual("எண் 11/2", renderer.render("11/2")[0])
        self.assertEqual("பாலக்காடு", renderer.render("പാലക്കാട് (Palakkad)")[0])
        self.assertEqual("கொச்சி / கோழிக்கோடு", renderer.render("Kochi / Kozhikode")[0])
        self.assertEqual("வை", southern_name("வை"))
        self.assertIsNone(tamil_name("வை"))  # Existing pilot evidence criteria unchanged.
        for bad in ("A", "123", "தமிழ் ABC", "தமிழ் ಕನ್ನಡ", "தமிழ்\u200c"):
            self.assertIsNone(southern_name(bad))

    def test_exact_source_and_full_field_coverage(self):
        a = {**village(), "district": "Palakkad", "state": "Kerala", "state_code": "IN-KL"}
        b = {**a, "id": 2, "latitude": 9.0, "sub_district": None}
        evidence = match_pack({1:a}, {}, {("node",1):node()})
        names, methods = complete("KL", {1:a, 2:b}, {}, evidence)
        self.assertEqual(7, len(names))
        self.assertIn((1,"name","திற்பரப்பு","verified_name"), names)
        self.assertFalse(any(i==2 and kind=="verified_name" for i,_,_,kind in names))
        self.assertEqual("exact_osm_source", methods[1,"name"])
        self.assertTrue(all(southern_name(n)==n for _,_,n,_ in names))
        with self.assertRaises(ValueError):
            complete("KL", {1:{**a,"longitude":78}}, {}, evidence)
        with self.assertRaises(ValueError):
            complete("KL", {1:a}, {}, {"names":evidence["names"]*2})

    def test_pinned_evidence_inventory(self):
        e=read_evidence()
        self.assertEqual(set(PACKS),set(e["packs"]))
        self.assertEqual(777,sum(len(p["names"]) for p in e["packs"].values()))


if __name__ == "__main__":
    unittest.main()
