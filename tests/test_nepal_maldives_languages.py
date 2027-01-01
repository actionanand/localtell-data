import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import nepal_maldives_transliteration as tr
import stage_nepal_maldives_languages as stage
from validate_runtime_catalog import validate_localized_names_manifest

class NeighbourNameTests(unittest.TestCase):
    def test_country_language_policy(self):
        with self.assertRaises(ValueError):tr.render("Malé","MV","sa")
        with self.assertRaises(ValueError):tr.render("Kathmandu","IN","ta")

    def test_major_names_and_final_consonant(self):
        for raw,cc,lang,want in [
            ("Kathmandu","NP","ta","காத்மாண்டு"),("Kathmandu","NP","sa","काठमाण्डू"),
            ("Janakpur","NP","sa","जनकपुर्"),("Pokhara","NP","ta","பொக்ரா"),
            ("Lumbini","NP","sa","लुम्बिनी"),("Malé","MV","ta","மாலே"),
            ("Fuvahmulah","MV","ta","ஃபுவமுலா")]:
            self.assertEqual(tr.render(raw,cc,lang)[0],want)

    def test_alias_dedup_and_numeric_id(self):
        raw="Bayala Barekot 01 (बयाला बारेकोट 01)"
        for l in stage.LANGS["NP"]:
            value,_=tr.render(raw,"NP",l)
            self.assertEqual(tr.numbers(value),{"01":1})
            self.assertNotIn("(",value)
        with self.assertRaises(ValueError):tr.render("Bayala 01 (बयाला २)","NP","sa")

    def test_native_script_not_leaked(self):
        for raw in ["Ramgram (रामग्राम)","Hillary Step (希拉里台阶)","Hidden Valley (Нidden Valley)",
                    "Chhanaa Pali (छना (Chhanaa) पाली)"]:
            for lang in stage.LANGS["NP"]:
                value,_=tr.render(raw,"NP",lang)
                self.assertEqual(tr.validate(value,lang),value)

    def test_dhivehi_digraphs(self):
        self.assertEqual(tr.word("dha","MV","ta"),"த")
        self.assertEqual(tr.word("da","MV","ta"),"ட")
        self.assertEqual(tr.word("tha","MV","ta"),"த")
        self.assertEqual(tr.word("ta","MV","ta"),"ட")
        self.assertEqual(tr.word("lha","MV","ta"),"ள")
        self.assertEqual(tr.word("gna","MV","ta"),"ஞ")

    def test_missing_fields_not_invented(self):
        rows={1:dict(name="Lumbini",district="Kapilvastu",state="Lumbini Province",sub_district=None)}
        result,_=stage.expected(rows,"NP","ta")
        self.assertEqual({r[:2] for r in result},{(1,"name"),(1,"district"),(1,"state")})

    def test_exact_base_binding(self):
        base={"id":"NP-P1","version":2,"sha256":"a"*64}
        e=stage.offer(base,"NP","ta")
        e.update(sha256="b"*64,compressedBytes=1,uncompressedBytes=10)
        m=dict(countryCode="NP",packs=[base])
        doc=dict(schemaVersion=1,countryCode="NP",packs=[e])
        self.assertEqual(validate_localized_names_manifest(doc,"NP",m),1)
        for key,v in [("basePackSha256","c"*64),("basePackVersion",1)]:
            with self.assertRaises(ValueError):
                validate_localized_names_manifest({**doc,"packs":[{**e,key:v}]},"NP",m)

    def test_unmapped_input_fails_closed(self):
        with self.assertRaises(ValueError):tr.render("Unknown 日本","NP","ta")

if __name__=="__main__":unittest.main()
