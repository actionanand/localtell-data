import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/marine"))
from verify_complete_marine_names import (TABLE, COUNT, read_table, valid_label,
                                          validate_names, unique_json)

class CompleteMarineNamesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior = json.loads((ROOT / "documentation/reviews/world-marine-split-v2-names-evidence.json").read_text(encoding="utf-8"))
        cls.ids = {r["id"]: r["english"] for r in prior}
        cls.rows = read_table(TABLE, cls.ids)

    def test_exact_previous_english_inventory(self):
        self.assertEqual(COUNT, len(self.ids))
        for lang, field in (("ta", "tamil"), ("sa", "sanskrit")):
            self.assertEqual(COUNT, validate_names({i:r[field] for i,r in self.rows.items()}, self.ids, lang))

    def test_script_and_orthography(self):
        for text in ["हड्सन्-उपसागरः", "ब्रिस्टल्-समुद्रमार्गः", "वङ्गोपसागरः"]:
            self.assertTrue(valid_label(text, "sa"))
        self.assertTrue(valid_label("வங்காள விரிகுடா", "ta"))
        for text in ["", "Sea समुद्रः", "क़", "कॅ", "क\u200d", "्", " क", "क\n"]:
            self.assertFalse(valid_label(text, "sa"), repr(text))
        for text in ["", "கடல் East", "கடல் @", "கடல்\u200c", "க்\n", "்"]:
            self.assertFalse(valid_label(text, "ta"), repr(text))

    def test_missing_or_extra_id_fails_even_with_valid_script(self):
        labels = {i:r["tamil"] for i,r in self.rows.items()}
        first = next(iter(labels))
        del labels[first]
        with self.assertRaisesRegex(ValueError, "missing or extra"):
            validate_names(labels, self.ids, "ta")
        labels["NE-0"] = "கடல்"
        with self.assertRaisesRegex(ValueError, "missing or extra"):
            validate_names(labels, self.ids, "ta")

    def test_duplicate_json_key_fails(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "test.json"
            file.write_text('{"NE-1":"a","NE-1":"b"}')
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                unique_json(file)

    def test_wrong_or_duplicate_table_identity_fails(self):
        contents = TABLE.read_text(encoding="utf-8").splitlines()
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "labels.tsv"
            file.write_text("\n".join([contents[0], contents[1], contents[1], *contents[3:]])+"\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate/mismatched"):
                read_table(file, self.ids)

    def test_attestation_and_halants(self):
        rows = {r["english"]:r for r in self.rows.values()}
        for english, sanskrit in [("Indian Ocean", "हिन्दमहासागरः"), ("Bay of Bengal", "वङ्गोपसागरः")]:
            self.assertEqual(sanskrit, rows[english]["sanskrit"])
            self.assertEqual("modern_sanskrit_attestation", rows[english]["sanskritStatus"])
            self.assertTrue(rows[english]["evidenceUrl"].startswith("https://"))
        self.assertEqual("हड्सन्-उपसागरः", rows["Hudson Bay"]["sanskrit"])
        self.assertEqual("ब्रिस्टल्-समुद्रमार्गः", rows["Bristol Channel"]["sanskrit"])

if __name__ == "__main__":
    unittest.main()
