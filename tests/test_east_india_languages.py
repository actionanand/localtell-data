"""Eastern India language coverage and spelling regressions."""
from pathlib import Path
import sys
import unittest
from contextlib import closing
import sqlite3
import tempfile
import json
from copy import deepcopy
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import east_india_transliteration as tr
import stage_east_india_languages as stage
from stage_tamil_pilot import SCHEMA, meta_for, validate_sidecar


class EastLanguagesTest(unittest.TestCase):
    def test_state_display_spelling(self):
        for code, raw, ta, sa in (
            ("BR","Bihar","பீகார்","बिहारः"),
            ("JH","Jharkhand","ஜார்க்கண்ட்","झारखण्डः"),
            ("OD","Odisha","ஒடிசா","ओडिशा"),
            ("WB","West Bengal","மேற்கு வங்காளம்","पश्चिमी-बंगालः"),
        ):
            self.assertEqual(tr.render(raw, code, "ta")[0], ta)
            self.assertEqual(tr.render(raw, code, "sa", field="state")[0], sa)

    def test_sanskrit_names_and_roles(self):
        self.assertEqual(tr.render("অমরকানন (Amarkanan)", "WB", "sa", row={
            "id": 1128, "latitude": 23.3939714, "longitude": 87.110119, "place_type": "village",
            "district": "Bankura", "sub_district": "Gangajalghati",
        })[0], "अमर्कानन्")
        self.assertTrue(tr.render("Jagatsinghapur", "OD", "sa")[0].endswith("पुर्"))
        self.assertTrue(tr.render("Koraput district", "OD", "sa")[0].endswith(" जनपदः"))

    def test_reviewed_names_and_script(self):
        for raw in tr.REVIEWED:
            for lang in stage.LANGUAGES:
                name, kind, _ = tr.render(raw, "WB", lang)
                self.assertEqual(name, tr.validate(name, lang))
                if lang == "ta":
                    self.assertEqual(kind, "reviewed_transliteration")

    def test_native_aliases_and_separator(self):
        with self.assertRaises(ValueError):
            tr.render("未確認", "WB", "sa")
        self.assertEqual(tr.render("গু", "WB", "sa")[0], "गु")
        for raw in ("অমরকানন (Amarkanan)", "ଟଭାଗୋଲରାଗଡ଼ (Tavagolaragarh)",
                    "گوملا (Gumla)", "तेर्हगाछ (Terhagachh)",
                    "Atalguda"+chr(92),"Bahadur Bagicha Para;Sri Sai Mandir","Bansgarh ? Village"):
            for lang in stage.LANGUAGES:
                name, _, _ = tr.render(raw,"WB",lang)
                self.assertEqual(name,tr.validate(name,lang))
                self.assertFalse(any(c.isascii() and c.isalpha() for c in name))

    def test_inventory(self):
        self.assertEqual(set(stage.PACKS),{"BR","JH","OD","WB"})
        self.assertEqual(sum(v[1] for v in stage.PACKS.values()),28159)
        self.assertEqual(sum(v[2] for v in stage.PACKS.values()),112507)
        self.assertEqual(len(stage.PRIOR_PACKS),16)

    def test_prior_catalog_preservation(self):
        bases = {code: {"id": code, "version": info[0], "sha256": "a"*64}
                 for code, info in {**stage.PACKS, **stage.central.PACKS}.items()}
        for code in stage.central.PRIOR_PACKS:
            bases[code] = {"id": code, "version": 1, "sha256": "a"*64}
        base = {"packs": list(bases.values())}
        def entry(code, lang, tag):
            offer = stage.central.offer(bases[code], lang)
            offer["downloadUrl"] = offer["downloadUrl"].replace(stage.central.RELEASE_TAG, tag)
            return {**offer, "compressedBytes": 1, "uncompressedBytes": 1, "sha256": "b"*64}
        original = {"schemaVersion": 1, "countryCode": "IN", "packs": [
            entry(code, lang, "localized-names-in-v1")
            for code in sorted(stage.central.PRIOR_PACKS) for lang in stage.LANGUAGES]}
        combined = {**original, "packs": original["packs"] + [
            entry(code, lang, stage.central.RELEASE_TAG)
            for code in stage.central.PACKS for lang in stage.LANGUAGES]}
        with tempfile.TemporaryDirectory() as t:
            directory = Path(t)
            base_path = directory / "manifest.json"
            base_path.write_text(json.dumps(base))
            path = directory / "prior.json"
            with patch.object(stage, "BASE_SHA", stage.sha256(base_path)):
                path.write_text(json.dumps(combined))
                self.assertEqual(stage.inputs(directory, path)[2], combined)
                changed = deepcopy(combined)
                changed["packs"][0]["basePackSha256"] = "c"*64
                path.write_text(json.dumps(changed))
                with self.assertRaises(ValueError):
                    stage.inputs(directory, path)
                changed = deepcopy(combined)
                changed["packs"].append(changed["packs"][-1])
                path.write_text(json.dumps(changed))
                with self.assertRaises(ValueError):
                    stage.inputs(directory, path)

    def test_exact_identity(self):
        rows={1:{"name":"Konark","district":"Puri","state":"Odisha","sub_district":None},
              2:{"name":"Jagannath","district":"Puri","state":"Odisha","sub_district":"Puri"}}
        for lang in stage.LANGUAGES:
            names,reasons=stage.complete("OD",rows,lang)
            self.assertEqual(len(names),7)
            self.assertEqual(set(reasons),stage.required_rows(rows))
            with self.assertRaises(ValueError):
                stage.coverage(rows,names[:-1],lang)
            offer=stage.offer({"id":"OD","version":6,"sha256":"a"*64},lang)
            with tempfile.TemporaryDirectory() as t:
                db=Path(t)/"names.db"
                with closing(sqlite3.connect(db)) as c, c:
                    c.executescript(SCHEMA)
                    c.executemany("insert into pack_meta values (?,?)",meta_for(offer).items())
                    c.executemany("insert into localized_place_name values (?,?,?,?)",names)
                validate_sidecar(db,offer,names,rows,name_validator=lambda n:tr.validate(n,lang))
                with self.assertRaises(ValueError):
                    validate_sidecar(db,{**offer,"basePackVersion":5},names,rows,name_validator=lambda n:tr.validate(n,lang))


if __name__=="__main__":
    unittest.main()
