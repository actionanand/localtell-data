"""Regression tests for the western India/Andaman sidecar staging contract."""
from pathlib import Path
from contextlib import closing
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import stage_west_india_languages as stage
from stage_tamil_pilot import SCHEMA, meta_for, validate_sidecar
from west_india_transliteration import render, validate


class WestLanguagesTest(unittest.TestCase):
    def test_reviewed_names(self):
        for code, original, expected in (
            ("MH", "Mumbai", "மும்பை"), ("MH", "Pune", "புனே"),
            ("MH", "Pimpalgaon", "பிம்பல்காவ்"), ("GJ", "Ahmedabad", "அகமதாபாத்"),
            ("GA", "Goa", "கோவா"), ("DH", "Daman", "டாமன்"),
            ("AN", "Sri Vijaya Puram", "ஸ்ரீ விஜயபுரம்"),
        ):
            self.assertEqual(render(original, code, "ta"),
                             (expected, "reviewed_transliteration", "reviewed_display_spelling"))
        self.assertEqual(render("Goa", "GA", "sa", field="state")[0], "गोवा")
        self.assertEqual(render("Sri Vijaya Puram", "AN", "sa", row={
            "id": 17, "latitude": 11.6645348, "longitude": 92.7390448,
            "place_type": "city", "district": "South Andaman",
        })[0], "श्री विजय पुरम्")
        self.assertEqual(render("Gandhinagar", "GJ", "sa", field="district", row={"state": "Gujarat"})[0], "गान्धीनगर्")

    def test_native_source_and_nested_aliases(self):
        out, kind, reason = render("અંબાર (અમારા ) (Ambara (Amara))", "GJ", "ta")
        self.assertEqual((kind, reason), ("generated_transliteration", "source_native_script"))
        self.assertEqual(out, render("અંબાર (અમારા )", "GJ", "ta")[0])
        self.assertEqual(validate(out, "ta"), out)
        qualified = render("ફુલાય (Fulay (Bhuj))", "GJ", "ta")[0]
        self.assertIn(render("Bhuj", "GJ", "ta")[0], qualified)
        self.assertEqual(render("લખપત (Lakhpat)", "GJ", "sa")[0], "लख्पत्")
        self.assertTrue(render("ચિત્રોડ", "GJ", "sa")[2].startswith("Requires manual review."))

    def test_numeric_short_and_mixed_labels(self):
        self.assertEqual(render("15882", "GJ", "ta")[0], "எண் 15882")
        self.assertEqual(render("15882", "GJ", "sa")[0], "संख्या 15882")
        for code, name in (("GJ", "Chitrod / ચિત્રોડ"), ("MH", "R/N"),
                           ("GA", "Gogolá"), ("AN", "U-rèk-ka (Malacca)"),
                           ("MH", "Wadagoan {Jadhav }"), ("MH", "Shirur Anantpal (इ"),
                           ("GJ", "IFFCO કોલોની"), ("MH", "Krashna Nagar#")):
            for lang in stage.LANGUAGES:
                out, _, _ = render(name, code, lang)
                self.assertEqual(validate(out, lang), out)
                self.assertFalse(any(c.isascii() and c.isalpha() for c in out))

    def test_wrong_script_and_controls_rejected(self):
        self.assertIsNone(validate("மும்பை Mumbai", "ta"))
        self.assertIsNone(validate("गुजरात ગુજરાત", "sa"))
        self.assertIsNone(validate("मुम्बई\u200b", "sa"))
        self.assertIsNone(validate("15882", "ta"))

    def test_exact_coverage_and_database_binding(self):
        rows = {1: {"name": "Mumbai", "sub_district": None, "district": "Mumbai City District", "state": "Maharashtra"},
                2: {"name": "Tanda", "sub_district": "  ", "district": "Pune", "state": "Maharashtra"}}
        for lang in stage.LANGUAGES:
            expected, reasons = stage.complete("MH", rows, lang)
            self.assertEqual(len(expected), 6)
            self.assertEqual(set(reasons), stage.required_rows(rows))
            for malformed in (expected[:-1], expected + [expected[0]],
                              expected + [(1, "sub_district", expected[0][2], "generated_transliteration")],
                              [(99, *expected[0][1:])] + expected[1:]):
                with self.assertRaises(ValueError):
                    stage.coverage(rows, malformed, lang)
            entry = stage.offer({"id": "MH", "version": 6, "sha256": "a"*64}, lang)
            with tempfile.TemporaryDirectory() as tmp:
                db = Path(tmp) / "names.db"
                with closing(sqlite3.connect(db)) as con, con:
                    con.executescript(SCHEMA)
                    con.executemany("INSERT INTO pack_meta VALUES (?,?)", meta_for(entry).items())
                    con.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)", expected)
                validate_sidecar(db, entry, expected, rows, name_validator=lambda n: validate(n, lang))
                with self.assertRaises(ValueError):
                    validate_sidecar(db, {**entry, "basePackSha256": "b"*64}, expected, rows,
                                     name_validator=lambda n: validate(n, lang))

    def test_inventory(self):
        self.assertEqual(set(stage.PACKS), {"AN", "MH", "GJ", "GA", "DH"})
        self.assertFalse(set(stage.PACKS) & stage.PRIOR_PACKS)
        self.assertEqual(sum(x[1] for x in stage.PACKS.values()), 39954)
        self.assertEqual(sum(x[2] for x in stage.PACKS.values()), 158735)


if __name__ == "__main__":
    unittest.main()
