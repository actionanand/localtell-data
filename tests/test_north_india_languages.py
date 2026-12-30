"""Northern India review, source scope, orthography and publication guards."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))

import north_india_transliteration as tr
import stage_north_india_languages as stage


class NorthLanguagesTest(unittest.TestCase):
    def test_states_and_scope(self):
        for code,(state,tamil,sanskrit,attested) in tr.STATES.items():
            for language,expected in (("ta",tamil),("sa",sanskrit)):
                value,kind,_=tr.render(state,code,language,field="state",row={"state":state})
                self.assertEqual(value,expected)
                self.assertEqual(kind,"verified_name" if attested else "reviewed_transliteration")
                self.assertNotEqual(tr.render(state,code,language,field="name",
                    row={"state":state,"place_type":"village"})[1],"verified_name")
    def test_city_evidence_exact_identity(self):
        row={"id":158,"state":"Rajasthan","place_type":"city","district":"Jaipur",
             "latitude":26.9154576,"longitude":75.8189817}
        self.assertEqual(tr.render("Jaipur","RJ","sa",row=row)[:2],("जयपुरम्","verified_name"))
        for wrong in ({"latitude":0},{"id":1},{"district":"Alwar"},{"place_type":"village"}):
            self.assertNotEqual(tr.render("Jaipur","RJ","sa",row={**row,**wrong})[1],"verified_name")
    def test_district_evidence_exact_owner(self):
        row={"state":"Rajasthan","district":"Ajmer"}
        self.assertEqual(tr.render("Ajmer","RJ","sa",field="district",row=row)[1],"verified_name")
        self.assertNotEqual(tr.render("Ajmer","RJ","sa",field="name",row=row)[1],"verified_name")
        self.assertNotEqual(tr.render("Ajmer","RJ","sa",field="district",row={**row,"district":"Alwar"})[1],"verified_name")
    def test_qualifiers_and_script(self):
        self.assertEqual(tr.render("Nallur (East)","RJ","ta")[0],"நல்லூர் (கிழக்கு)")
        self.assertEqual(tr.render("நல்லூர் (East)","RJ","ta")[0],"நல்லூர் (கிழக்கு)")
        self.assertEqual(tr.render("Nallur (East)","RJ","sa")[0],"नल्लूर् (पूर्व)")
        for lang,word in (("ta","கோயில்"),("sa","मन्दिरम्")):
            self.assertIn(word,tr.render("Nallur Temple","RJ",lang)[0])
        for lang in stage.LANGUAGES:
            self.assertEqual(tr.render("Nallur (Nallur)","RJ",lang)[0],tr.render("Nallur","RJ",lang)[0])
            self.assertIn("001",tr.render("Antroli(001)","HP",lang)[0])
            self.assertIn("4",tr.render("Sector IV","CH",lang)[0])
            value=tr.render("Moti Bagh (East)","DL",lang)[0]
            self.assertEqual(tr.validate(value,lang),value)
    def test_halants_not_guessed_grammatical_endings(self):
        self.assertEqual(tr.render("Nallur","RJ","sa")[0],"नल्लूर्")
        self.assertTrue(tr.render("Amarkan","RJ","sa")[0].endswith("न्"))
        self.assertTrue(tr.render("Sukhpuri","HR","sa")[0].endswith("ी"))
        self.assertTrue(tr.render("Jaipur","RJ","sa")[0].endswith("र्"))
    def test_native_gurmukhi_qualifier_retained(self):
        for lang,expected in (("ta","புஆத்"),("sa","पुआध्")):
            name,kind,reason=tr.render("ਬਲਾਣਾ ਪੁਆਧ (Balana)","HR",lang)
            self.assertIn(expected,name)
            self.assertEqual(kind,"generated_transliteration")
            self.assertIn("Requires manual review",reason)
    def test_urdu_and_distinct_alias(self):
        for l in stage.LANGUAGES:
            val,kind,reason=tr.render("دار الانوار (Civil Line Mohalla)","PB",l)
            self.assertIn("(",val)
            self.assertEqual(tr.validate(val,l),val)
            self.assertEqual(kind,"generated_transliteration")
            self.assertIn("distinct",reason)
            with self.assertRaises(ValueError):
                tr.render("پنسر","JK",l,row={"id":1})
            self.assertEqual(tr.render("پنسر","JK",l,row={"id":2525})[1],"generated_transliteration")
    def test_initials_and_numeric_identifiers(self):
        self.assertEqual(tr.render("1 ARM","RJ","sa")[0],"1 ए.आर्.एम्")
        self.assertEqual(tr.render("1 ARM","RJ","ta")[0],"1 ஏ.ஆர்.எம்")
        for l in stage.LANGUAGES:
            value=tr.render("Jn1(24km To Aghem)","LA",l)[0]
            self.assertIn("1",value); self.assertIn("24",value)
    def test_required_field_coverage(self):
        rows={1:{"name":"Sector 1","district":"Chandigarh","sub_district":None,"state":"Chandigarh"}}
        for l in stage.LANGUAGES:
            names,reasons=stage.complete("CH",rows,l)
            self.assertEqual({(i,f) for i,f,_,_ in names},stage.required_rows(rows))
            self.assertEqual(set(reasons),stage.required_rows(rows))
            self.assertEqual(len(names),3)
    def test_reject_unreviewed_foreign_script(self):
        for l in stage.LANGUAGES:
            with self.assertRaises(ValueError):
                tr.render("未確認","RJ",l)
    def test_catalog_delta(self):
        bases={c:{"id":c,"version":1,"sha256":"a"*64} for c in stage.PRIOR_PACKS|set(stage.PACKS)}
        manifest={"packs":list(bases.values())}
        def offer(c,l):
            return {**stage.offer(bases[c],l),"compressedBytes":1,"uncompressedBytes":1,"sha256":"b"*64}
        prior={"schemaVersion":1,"countryCode":"IN","packs":[offer(c,l) for c in sorted(stage.PRIOR_PACKS) for l in stage.LANGUAGES]}
        combined={**prior,"packs":prior["packs"]+[offer(c,l) for c in stage.PACKS for l in stage.LANGUAGES]}
        self.assertEqual(len(stage.check_delta(manifest,prior,combined)),16)
        broken=deepcopy(combined);broken["packs"][0]["sha256"]="c"*64
        with self.assertRaises(ValueError):
            stage.check_delta(manifest,prior,broken)
        broken=deepcopy(combined);broken["packs"].pop()
        with self.assertRaises(ValueError):
            stage.check_delta(manifest,prior,broken)
    def test_stale_parent_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            (d/"manifest.json").write_text("{}")
            (d/"IN.json").write_text("{}")
            with self.assertRaises(ValueError):
                stage.inputs(d,d/"IN.json")

if __name__=="__main__":
    unittest.main()
