"""North-East localized-name coverage, provenance and publication guards."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))

import northeast_india_transliteration as tr
import stage_northeast_india_languages as stage


class NorthEastLanguagesTest(unittest.TestCase):
    def test_attested_states_are_owner_scoped(self):
        for code,(state,tamil,sanskrit) in tr.STATES.items():
            for lang,expected in (("ta",tamil),("sa",sanskrit)):
                self.assertEqual(tr.render(state,code,lang,field="state",row={"state":state})[:2],
                                 (expected,"verified_name"))
                self.assertEqual(tr.render(state,code,lang,row={"state":state,"place_type":"administrative_boundary","admin_level":4})[:2],
                                 (expected,"verified_name"))
                self.assertNotEqual(tr.render(state,code,lang,row={"state":state,"place_type":"village"})[1],"verified_name")
                self.assertEqual(tr.validate(expected,lang),expected)

    def test_city_attestation_scope(self):
        for (code,pid),(name,district,kind,lat,lon,spelling) in tr.CITY_SA.items():
            row={"id":pid,"state":tr.STATES[code][0],"district":district,"place_type":kind,
                 "latitude":lat,"longitude":lon}
            self.assertEqual(tr.render(name,code,"sa",row=row)[:2],(spelling,"verified_name"))
            for wrong in ({"id":-1},{"latitude":0},{"district":"Other"},{"place_type":"village"}):
                self.assertNotEqual(tr.render(name,code,"sa",row={**row,**wrong})[1],"verified_name")
            self.assertNotEqual(tr.render(name,code,"sa",field="district",row=row)[1],"verified_name")

    def test_native_pairs_preserve_only_one_reading(self):
        for (code,raw),reading in tr.PAIRS.items():
            for lang in stage.LANGUAGES:
                val,kind,reason=tr.render(raw,code,lang)
                self.assertEqual(val,tr.roman_label(reading,code,lang))
                self.assertEqual(tr.validate(val,lang),val)
                self.assertEqual(kind,"generated_transliteration")
                self.assertIn("Requires manual review",reason)
        self.assertIn("தெற்கு",tr.render("Dakhin Udaipur, Hojai, দখিন উদয়পুর","AS","ta")[0])

    def test_native_pair_rejects_unreviewed_script_or_pack(self):
        for lang in stage.LANGUAGES:
            with self.assertRaises(ValueError):tr.render("অজানা","AS",lang)
            with self.assertRaises(ValueError):tr.render("পল্টন বজাৰ (Paltan Bazaar)","TR",lang)

    def test_direction_pairs_and_uncertainty(self):
        for code,raw in (("NL","ONGPANGKONG (N)"),("AR","Chumi Gyatse (N)")):
            self.assertTrue(tr.render(raw,code,"ta")[0].endswith("(வடக்கு)"))
            self.assertTrue(tr.render(raw,code,"sa")[0].endswith("(उत्तर)"))
        self.assertIn("எல்",tr.render("Example (L)","NL","ta")[0])
        for lang in stage.LANGUAGES:
            val=tr.render("Approximate nearby: Tawang","AR",lang)[0]
            self.assertTrue(val.startswith(tr.PHRASES["approximate nearby"][lang=="sa"]+":"))
            val=tr.render("Administrative area: Tawang","AR",lang)[0]
            self.assertTrue(val.startswith(tr.PHRASES["administrative area"][lang=="sa"]+":"))

    def test_roman_parts_numbers_and_units(self):
        for lang in stage.LANGUAGES:
            for label,n in (("Gonirgram Part-IV","4"),("Chotojalenga iV","4"),("Subansiri (Pt II)","2"),
                            ("Baisakhi(001)","001"),("Gohain Gaon(28th Mile)","28"),("Umrāngso (16km)","16")):
                self.assertIn(n,tr.render(label,"AS",lang)[0])
            val=tr.render("Poblun-II & III","AR",lang)[0]
            self.assertIn("2",val);self.assertIn("3",val)
            self.assertNotIn("5",tr.render("V. Haipijang","MN",lang)[0])
            self.assertEqual(tr.validate(val,lang),val)
        self.assertIn("பகுதி",tr.render("Subansiri (Pt II)","AS","ta")[0])
        self.assertIn("क्रमाङ्कः",tr.render("Gohain Gaon(28th Mile)","AR","sa")[0])

    def test_number_marker_does_not_replace_name(self):
        self.assertTrue(tr.render("No.2 Santipur","AS","ta")[0].startswith("எண் 2 "))
        self.assertTrue(tr.render("No-aotlah III","MZ","ta")[0].startswith("நொ-"))
        self.assertTrue(tr.render("No-aotlah","MZ","sa")[0].startswith("नो-"))

    def test_acronyms_not_english_or_guessed_expansions(self):
        self.assertIn("ஏ.டி.சி",tr.render("Example ADC","AR","ta")[0])
        self.assertIn("ए.डी.सी",tr.render("Example ADC","AR","sa")[0])
        self.assertIn("आर्.एफ्.",tr.render("West Kalajari R.F. Part","TR","sa")[0])
        self.assertNotIn("़",tr.render("Z. Road","AS","sa")[0])

    def test_regional_nasal_vowels_and_halants(self):
        self.assertEqual(tr.render("Aizawl","MZ","ta")[0],"ஐஜோல்")
        self.assertEqual(tr.render("Aizawl","MZ","sa")[0],"ऐजोल्")
        self.assertEqual(tr.word("Vanglai","MZ","sa"),"वङ्लै")
        self.assertEqual(tr.word("Kâwk","MZ","sa"),"कोक्")
        self.assertTrue(tr.word("Peng","MZ","sa").endswith("ङ्"))
        self.assertTrue(tr.word("Shillong","ML","sa").endswith("ङ्"))
        self.assertTrue(tr.word("Cherrapunji","ML","sa").endswith("ि"))
        self.assertEqual(tr.word("Amarkan","AS","sa"),"अमर्कन्")

    def test_sohra_equivalence_bound_to_owner(self):
        row={"id":5,"state":"Meghalaya","district":"East Khasi Hills","sub_district":"Shella Bholaganj",
             "place_type":"town","latitude":25.2777336,"longitude":91.7292416}
        for lang in stage.LANGUAGES:
            value,kind,reason=tr.render("Sohra (Cherrapunji)","ML",lang,row=row)
            self.assertEqual(value,tr.word("Sohra","ML",lang))
            self.assertEqual(kind,"generated_transliteration")
            self.assertIn(tr.SOHRA_SOURCE,reason)
            self.assertIn("(",tr.render("Sohra (Cherrapunji)","ML",lang,row={**row,"id":99})[0])
            self.assertIn("(",tr.render("Lohry (Laty)","ML",lang)[0])

    def test_required_fields_and_provenance(self):
        rows={1:{"name":"Ngai","district":"Aizawl","sub_district":None,"state":"Mizoram"}}
        for lang in stage.LANGUAGES:
            data,reasons=stage.complete("MZ",rows,lang)
            self.assertEqual({(i,f) for i,f,_,_ in data},stage.required_rows(rows))
            self.assertEqual(set(reasons),stage.required_rows(rows))
            self.assertEqual(len(data),3)

    def test_catalog_delta(self):
        bases={c:{"id":c,"version":1,"sha256":"a"*64} for c in stage.PRIOR_PACKS|set(stage.PACKS)}
        manifest={"packs":list(bases.values())}
        def offer(c,l):
            return {**stage.offer(bases[c],l),"compressedBytes":1,"uncompressedBytes":1,"sha256":"b"*64}
        prior={"schemaVersion":1,"countryCode":"IN","packs":[offer(c,l) for c in sorted(stage.PRIOR_PACKS) for l in stage.LANGUAGES]}
        combined={**prior,"packs":prior["packs"]+[offer(c,l) for c in stage.PACKS for l in stage.LANGUAGES]}
        self.assertEqual(len(prior["packs"]),56)
        self.assertEqual(len(combined["packs"]),72)
        self.assertEqual(len(stage.check_delta(manifest,prior,combined)),16)
        broken=deepcopy(combined);broken["packs"][0]["sha256"]="c"*64
        with self.assertRaises(ValueError):stage.check_delta(manifest,prior,broken)
        broken=deepcopy(combined);broken["schemaVersion"]=2
        with self.assertRaises(ValueError):stage.check_delta(manifest,prior,broken)
        broken=deepcopy(combined);broken["packs"].pop()
        with self.assertRaises(ValueError):stage.check_delta(manifest,prior,broken)

    def test_stale_parent_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/"manifest.json").write_text("{}");(d/"IN.json").write_text("{}")
            with self.assertRaises(ValueError):stage.inputs(d,d/"IN.json")


if __name__=="__main__":
    unittest.main()
