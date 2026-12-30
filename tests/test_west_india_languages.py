"""Regression tests for the western India/Andaman sidecar staging contract."""
from pathlib import Path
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
        examples = [
            ("MH", "Mumbai", "மும்பை", "मुम्बई"),
            ("MH", "Pune", "புனே", "पुणे"),
            ("MH", "Pimpalgaon", "பிம்பல்காவ்", "पिम्पलगाव्"),
            ("GJ", "Ahmedabad", "அகமதாபாத்", "अहमदाबाद्"),
            ("GA", "Goa", "கோவா", "गोवा"),
            ("DH", "Daman", "டாமன்", "दमन्"),
            ("AN", "Sri Vijaya Puram", "ஸ்ரீ விஜயபுரம்", "श्रीविजयपुरम्"),
        ]
        for code, original, ta, sa in examples:
            for lang, expected in (("ta", ta), ("sa", sa)):
                self.assertEqual(render(original, code, lang),
                                 (expected, "reviewed_transliteration", "reviewed_display_spelling"))

    def test_native_source_and_nested_aliases(self):
        for lang in stage.LANGUAGES:
            out, kind, reason = render("અંબાર (અમારા ) (Ambara (Amara))", "GJ", lang)
            self.assertEqual((kind, reason), ("generated_transliteration", "source_native_script"))
            self.assertEqual(out, render("અંબાર (અમારા )", "GJ", lang)[0])
            self.assertEqual(validate(out, lang), out)
            qualified = render("ફુલાય (Fulay (Bhuj))", "GJ", lang)[0]
            self.assertIn(render("Bhuj", "GJ", lang)[0], qualified)
            out, kind, reason = render("शेवगाव (Shevgaon)", "MH", lang)
            self.assertEqual(reason, "source_native_script")
            self.assertEqual(out, render("शेवगाव", "MH", lang)[0])
            self.assertEqual(validate(out, lang), out)
        self.assertEqual(render("ચિત્રોડ", "GJ", "sa")[0], "चित्रोड्")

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
                with sqlite3.connect(db) as con:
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
