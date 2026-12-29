"""Regression tests for complete Tamil display coverage and honest provenance."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from tamil_transliteration import TamilTransliterator, learn_affixes, phonetic, join_compound
from stage_tamil_pilot import complete_rows, prepare_rows, tamil_name
from test_tamil_pilot import village, node
from collect_tamil_pilot_evidence import match_pack


class TamilTransliterationTest(unittest.TestCase):
    def test_approved_samples(self):
        renderer = TamilTransliterator()
        samples = {
            "Nandanam": "நந்தனம்", "Somangalam": "சோமங்கலம்",
            "Attippalaiyam": "அத்திப்பாளையம்", "Ramalingapuram": "இராமலிங்கபுரம்",
            "Mettupatti": "மேட்டுப்பட்டி", "Ramanayakkanpudur": "இராமநாயக்கன்புதூர்",
            "Thoppapuram": "தோப்பாபுரம்", "Vellankuzhi": "வெள்ளங்குழி",
            "Panayur": "பனையூர்", "Kallakudy": "கல்லக்குடி", "Vadapalani": "வடபழனி",
            "Manjampatti": "மஞ்சம்பட்டி", "Nettapakkam": "நெட்டப்பாக்கம்",
            "Pudukuppam": "புதுக்குப்பம்", "Mahé": "மாஹே", "Yanam": "ஏனாம்",
            "MGR Nagar": "எம்.ஜி.ஆர். நகர்", "NGO Colony": "என்.ஜி.ஓ. காலனி",
            "A.D. Street": "ஏ.டி. தெரு", "Karaikal Port": "காரைக்கால் துறைமுகம்",
            "Mandapam Camp": "மண்டபம் முகாம்", "Akkampettai Beach": "அக்கம்பேட்டை கடற்கரை",
            "Nehru Nagar": "நேரு நகர்", "Sector 3": "செக்டர் 3",
        }
        for source, expected in samples.items():
            with self.subTest(source=source):
                self.assertEqual((expected, "reviewed_spellings"), renderer.render(source))

    def test_generated_examples_and_script(self):
        renderer = TamilTransliterator()
        for source, expected in (
            ("Rāmāpālaiyam", "ராமாபாளையம்"),
            ("Nallūr", "நல்லூர்"),
            ("Phase II", "கட்டம் 2"),
            ("ICF Colony", "ஐ.சி.எஃப். காலனி"),
            ("Kollai", "கொல்லை"),
            ("Flower Bazaar", "ஃப்ளவர் பஜார்"),
            ("Kurumbapatticolony", "குரும்பபட்டி காலனி"),
            ("Vilangudy", "விலங்குடி"),
        ):
            with self.subTest(source=source):
                name, method = renderer.render(source)
                self.assertEqual(expected, name)
                self.assertEqual("rule_based_transliteration", method)
                self.assertEqual(name, tamil_name(name))
        self.assertEqual("குமாரூர்", join_compound("குமார்","ஊர்"))
        self.assertEqual("செங்குட்டை", join_compound("செங்","உட்டை"))
        self.assertNotIn("்்", phonetic("Max"))
        with self.assertRaises(ValueError):
            renderer.render("中文")

    def test_reuse_spelling_is_not_verified_identity(self):
        renderer = TamilTransliterator([
            ("District A", "Nalloor", "நல்லூர்"),
            ("District B", "Nalloor", "நள்ளூர்"),
        ])
        self.assertEqual(("நல்லூர்", "reference_spelling_hint"), renderer.render("Nalloor", "District A"))
        self.assertEqual(("நள்ளூர்", "reference_spelling_hint"), renderer.render("Nalloor", "District B"))
        self.assertEqual("rule_based_transliteration", renderer.render("Nalloor", "District C")[1])
        self.assertEqual(("நல்லூர்", "reference_spelling_hint"), renderer.render("Nallor", "District A"))

    def test_affixes_require_repeated_consistent_source_spelling(self):
        pre,suf=learn_affixes([("Mettupatti","மேட்டுப்பட்டி"),("Mettupudur","மேட்டுப்புதூர்"),
                              ("Mettukadu","மேட்டுக்காடு"),("Kattupatti","காட்டுப்பட்டி")])
        self.assertNotIn("kattu",pre)
        self.assertIn("mettu",pre)
        self.assertEqual("மேட்டு",pre["mettu"])

    def test_all_populated_fields_and_verified_priority(self):
        rows = {
            1: village(1),
            2: {**village(2), "name":"Nandanam", "sub_district":None},
            3: {**village(3), "name":"Rāmāpālaiyam"},
        }
        evidence = match_pack({1:rows[1]}, {}, {("node",1):node()})
        verified,_ = prepare_rows("TN",rows,{},evidence,[])
        final,sources = complete_rows("TN",rows,{},evidence,[])
        self.assertTrue(set(verified).issubset(final))
        self.assertEqual(11,len(final))
        self.assertNotIn((2,"sub_district"),sources)
        self.assertIn((1,"name","திற்பரப்பு","verified_name"),final)
        self.assertIn((2,"name","நந்தனம்","reviewed_transliteration"),final)
        self.assertIn((3,"name","ராமாபாளையம்","generated_transliteration"),final)
        self.assertTrue(all(tamil_name(name)==name for _,_,name,_ in final))
        self.assertTrue(all(sources[i,f] for i,f,_,_ in final))

    def test_source_backed_name_wins_over_reviewed_fallback(self):
        row = {**village(), "name":"Nandanam"}
        source = {**node(),"tags":{**node()["tags"],"name":"Nandanam","name:ta":"நந்தனப்பகுதி"}}
        evidence=match_pack({1:row},{},{("node",1):source})
        result,_=complete_rows("TN",{1:row},{},evidence)
        self.assertIn((1,"name","நந்தனப்பகுதி","verified_name"),result)


if __name__ == "__main__":
    unittest.main()
