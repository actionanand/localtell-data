"""Regression coverage for Central India names-only stage and spelling policy."""
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import central_india_transliteration as tr
import stage_central_india_languages as stage
from stage_tamil_pilot import SCHEMA, meta_for, validate_sidecar


class CentralLanguagesTest(unittest.TestCase):
    def test_state_names_and_halant(self):
        cases = (
            ("MP", "Madhya Pradesh", "மத்தியப் பிரதேசம்", "मध्यप्रदेशः"),
            ("CG", "Chhattisgarh", "சத்தீஸ்கர்", "छत्तीसगढप्रदेशः (छत्तीस्गढ्)"),
            ("UP", "Uttar Pradesh", "உத்தரப் பிரதேசம்", "उत्तरप्रदेशः"),
            ("UK", "Uttarakhand", "உத்தராகண்ட்", "उत्तराखण्डम्"),
        )
        for code, source, ta, sa in cases:
            for lang, expected in (("ta",ta),("sa",sa)):
                self.assertEqual(tr.render(source,code,lang),
                                 (expected,"reviewed_transliteration","reviewed_display_spelling"))
        self.assertIn("स्" + "ग", cases[1][3])
        self.assertNotIn("छत्तीसगढ्)", cases[1][3])

    def test_sanskrit_terms_and_reviewed_names(self):
        examples = {
            "Ujjain":"उज्जयिनी", "Varanasi":"वाराणसी",
            "Prayagraj":"प्रयागराजः", "Rishikesh":"ऋषिकेशः",
            "Badrinath":"बदरीनाथः", "Ganeshpur":"गणेशपुरम्",
            "Raipur":"राय्पुर्", "Bhopal":"भोपाल्",
            "Alirajpur Tehsil":"अलीराज्पुर् उपजनपदः",
            "Pithoragarh district":"पिथौरागढ् जनपदः",
            "Ramnagar":"रामनगरम्", "Ganga":"गङ्गा",
        }
        for raw, expected in examples.items():
            self.assertEqual(tr.render(raw,"MP","sa")[0],expected)

    def test_source_aliases_and_numerical_labels(self):
        examples = ("محلہ کلکتہ (Mohalla Kalkatta)", "गँजेनार (Ganjenar)",
                    "राजेंद्र प्रसाद चौक कोहका (Rajendra Prasad Chowk Kohka)",
                    "खाण्यासिनी Khanyasni", "Mewati Harraiya & abhaypur wale\u2060",
                    "P&T Colony", "Bamori Sala#", ">Karmodi", "admin_level",
                    "Administrative area: Varanasi district", "PV 60 Yaswantnagar",
                    "Musalüura", "Kānda FRH", "Tahsīl Balrāmpur")
        for raw in examples:
            for lang in stage.LANGUAGES:
                value,_,_ = tr.render(raw,"UP",lang)
                self.assertEqual(value,tr.validate(value,lang))
                self.assertFalse(any(c.isascii() and c.isalpha() for c in value))
        self.assertEqual(tr.render("7/4","CG","ta")[0],"எண் 7/4")
        self.assertEqual(tr.render("7/4","CG","sa")[0],"संख्या 7/4")
        with self.assertRaises(ValueError):
            tr.render("未確認","UP","sa")

    def test_reviewed_inventory_all_labels_valid(self):
        for raw, expected in tr.REVIEWED.items():
            for lang, value in zip(stage.LANGUAGES, expected):
                out,kind,_ = tr.render(raw,"MP",lang)
                self.assertEqual(out,tr.validate(out,lang))
                self.assertEqual(kind,"reviewed_transliteration")

    def test_inventory(self):
        self.assertEqual(set(stage.PACKS),{"MP","CG","UP","UK"})
        self.assertEqual(sum(x[1] for x in stage.PACKS.values()),56944)
        self.assertEqual(sum(x[2] for x in stage.PACKS.values()),227765)
        self.assertEqual(len(stage.PRIOR_PACKS),12)

    def test_exact_fields_and_sidecar_identity(self):
        rows={1:{"name":"Raipur","sub_district":None,"district":"Raipur","state":"Chhattisgarh"},
              2:{"name":"Village 1","sub_district":"Raipur Tahsil","district":"Raipur","state":"Chhattisgarh"}}
        for lang in stage.LANGUAGES:
            names,reasons=stage.complete("CG",rows,lang)
            self.assertEqual(len(names),7)
            self.assertEqual(set(reasons),stage.required_rows(rows))
            for bad in (names[:-1],names+[names[0]],names+[(1,"sub_district","x","generated_transliteration")]):
                with self.assertRaises(ValueError):
                    stage.coverage(rows,bad,lang)
            offer=stage.offer({"id":"CG","version":6,"sha256":"a"*64},lang)
            with tempfile.TemporaryDirectory() as t:
                db=Path(t)/"names.db"
                with sqlite3.connect(db) as c:
                    c.executescript(SCHEMA)
                    c.executemany("insert into pack_meta values (?,?)",meta_for(offer).items())
                    c.executemany("insert into localized_place_name values (?,?,?,?)",names)
                validate_sidecar(db,offer,names,rows,name_validator=lambda v:tr.validate(v,lang))
                with self.assertRaises(ValueError):
                    validate_sidecar(db,{**offer,"basePackVersion":5},names,rows,name_validator=lambda v:tr.validate(v,lang))


if __name__=="__main__":
    unittest.main()
