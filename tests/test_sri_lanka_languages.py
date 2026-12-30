"""LK evidence scope, language rules, schema-1 country binding and activation guards."""
from copy import deepcopy
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))

import sri_lanka_transliteration as tr
import stage_sri_lanka_languages as stage
from stage_tamil_pilot import SCHEMA, meta_for, validate_sidecar


class SriLankaLanguagesTest(unittest.TestCase):
    def row(self,code,pid):
        return {**tr.evidence()["places"][f"{code}|{pid}"]["base"],"id":pid}

    def test_all_official_provinces(self):
        self.assertEqual(len(tr.evidence()["provinces"]),9)
        for code,p in tr.evidence()["provinces"].items():
            raw=p["canonical"]+" Province"
            row={"state_code":code,"state":raw,"place_type":"administrative_boundary","admin_level":"4"}
            self.assertEqual(tr.render(raw,code,"ta",field="state",row=row)[:2],(p["tamil"],"verified_name"))
            self.assertEqual(tr.render(raw,code,"ta",row=row)[:2],(p["tamil"],"verified_name"))
            self.assertEqual(tr.render(raw,code,"sa",row=row)[1],"generated_transliteration")
            self.assertNotEqual(tr.render(raw,code,"ta",row={**row,"place_type":"village"})[1],"verified_name")

    def test_official_districts_and_restored_suffix(self):
        self.assertEqual(len(tr.evidence()["districts"]),25)
        for k,p in tr.evidence()["districts"].items():
            code,raw=k.split("|")
            row={"state_code":code,"district":raw,"place_type":"administrative_boundary","admin_level":"5"}
            self.assertTrue(p["tamil"].endswith(" மாவட்டம்"))
            self.assertEqual(tr.render(raw,code,"ta",field="district",row=row)[:2],(p["tamil"],"verified_name"))
            self.assertEqual(tr.render(raw,code,"ta",row=row)[:2],(p["tamil"],"verified_name"))
            self.assertNotEqual(tr.render(raw,code,"ta",field="district",row={**row,"state_code":"IN-TN"})[1],"verified_name")
            self.assertNotEqual(tr.render(raw,code,"ta",row={**row,"place_type":"village"})[1],"verified_name")
        self.assertEqual(tr.evidence()["districts"]["LK-4|Jaffna District"]["tamil"],"யாழ்ப்பாணம் மாவட்டம்")

    def test_exact_tamil_place_names(self):
        for code,pid,raw,name in (
            ("LK-1",1,"Colombo","கொழும்பு"),("LK-4",43,"Jaffna","யாழ்ப்பாணம்"),
            ("LK-2",110,"Kandy","கண்டி"),("LK-4",25,"Point Pedro","பருத்தித்துறை"),
            ("LK-5",1,"Trincomalee","திருகோணமலை"),("LK-5",83,"Batticaloa","மட்டக்களப்பு"),
            ("LK-8",8,"Kataragama","கதிர்காமம்")):
            row=self.row(code,pid)
            self.assertEqual(tr.render(raw,code,"ta",row=row)[:2],(name,"verified_name"))
            self.assertEqual(tr.render(raw,code,"sa",row=row)[1],"generated_transliteration")
            for wrong in ({"latitude":0},{"district":"Other District"},{"id":-1},{"place_type":"hamlet"}):
                self.assertNotEqual(tr.render(raw,code,"ta",row={**row,**wrong})[1],"verified_name")

    def test_same_name_different_places(self):
        for pid in (44,162):
            row=self.row("LK-4",pid)
            self.assertEqual(tr.render("Nallur","LK-4","ta",row=row)[:2],("நல்லூர்","verified_name"))
            self.assertEqual(tr.render("Nallur","LK-4","sa",row=row)[0],"नल्लूर्")
        self.assertNotEqual(tr.render("Nallur","LK-5","ta",row=self.row("LK-4",44))[1],"verified_name")

    def test_elephant_pass_exact_scope(self):
        code,pid,raw,district,kind,lat,lon=tr.ELEPHANT
        row={"id":pid,"name":raw,"state_code":code,"district":district,"place_type":kind,"latitude":lat,"longitude":lon}
        self.assertEqual(tr.render(raw,code,"ta",row=row)[:2],("ஆனையிறவு","verified_name"))
        self.assertNotEqual(tr.render(raw,code,"ta",row={**row,"id":99})[1],"verified_name")
        self.assertEqual(tr.render(raw,code,"sa",row=row)[0],"आनैयिरवु")

    def test_sanskrit_historical_name_not_modern_attestation(self):
        code,pid,raw,district,kind,lat,lon=tr.ANURADHA
        row={"id":pid,"name":raw,"state_code":code,"district":district,"place_type":kind,"latitude":lat,"longitude":lon}
        v,k,reason=tr.render(raw,code,"sa",row=row)
        self.assertEqual(v,"अनुराधपुरम्")
        self.assertEqual(k,"generated_transliteration")
        self.assertIn("modern city scope provisional",reason)

    def test_tamil_regional_endings_are_provisional(self):
        self.assertEqual(tr.roman_label("Nallur (East)","ta","LK-4"),"நல்லூர் (கிழக்கு)")
        self.assertEqual(tr.roman_label("Nallur (East)","sa","LK-4"),"नल्लूर् (पूर्व)")
        self.assertTrue(tr.roman_label("Mankulam","ta","LK-4").endswith("குளம்"))
        self.assertTrue(tr.roman_label("Mankulam","sa","LK-4").endswith("कुळम्"))
        self.assertNotEqual(tr.roman_label("Mankulam","ta","LK-1"),tr.roman_label("Mankulam","ta","LK-4"))

    def test_qualifiers_numbers_and_aliases(self):
        row=self.row("LK-4",134)
        self.assertEqual(tr.render("Ariyalai East","LK-4","ta",row=row)[0],"அரியாலை கிழக்கு")
        self.assertTrue(tr.render("Ariyalai East","LK-4","sa",row=row)[0].endswith("पूर्व"))
        self.assertFalse(tr.protects("Nallur East","நல்லூர்"))
        self.assertFalse(tr.protects("Tract 4","பிரிவு 5"))
        self.assertFalse(tr.protects("Kandy","கண்டி 5"))
        for lang in stage.LANGUAGES:
            v=tr.roman_label("Manickawatta 01 st Division",lang)
            self.assertIn("01",v)
            self.assertEqual(tr.validate(v,lang),v)
            v=tr.roman_label("Kogalla Kade Junction;Koggala Kade Junction",lang)
            self.assertIn(";",v)
            self.assertEqual(tr.validate(v,lang),v)

    def test_native_sinhala_graphemes(self):
        self.assertEqual(tr.sinhala("කොළඹ","sa"),"कोळम्ब")
        self.assertEqual(tr.sinhala("කොළඹ","ta"),"கொளம்ப")
        self.assertEqual(tr.sinhala("අනුරාධපුර","sa"),"अनुराधपुर")
        self.assertEqual(tr.sinhala("නල්ලූර්","sa"),"नल्लूर्")
        self.assertIn("ङ्",tr.sinhala("අලිමංකඩ","sa"))
        self.assertIn("ங்",tr.sinhala("අලිමංකඩ","ta"))

    def test_reject_foreign_script_and_unknown_native_label(self):
        for l,v in (("ta","நல்லூர் (East)"),("sa","नल्लूर् (East)")):
            self.assertIsNone(tr.validate(v,l))
            with self.assertRaises(ValueError):tr.render("未確認","LK-4",l)

    def test_required_fields_keep_blank_subdistrict_absent(self):
        rows={1:{"name":"Nallur","district":"Jaffna District","sub_district":None,"state":"Northern Province","state_code":"LK-4"}}
        for lang in stage.LANGUAGES:
            names,reasons=stage.complete("LK-4",rows,lang)
            self.assertEqual(len(names),3)
            self.assertEqual({(i,f) for i,f,_,_ in names},stage.required_rows(rows))
            self.assertEqual(set(reasons),stage.required_rows(rows))

    def test_country_metadata_default_stays_india(self):
        e={"packId":"LK-1","language":"ta","version":1,"basePackVersion":1,"basePackSha256":"a"*64}
        self.assertEqual(meta_for(e)["country_code"],"IN")
        self.assertEqual(meta_for(e,country_code="LK")["country_code"],"LK")
        data=[(1,"name","கொழும்பு","verified_name")]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"test.db"
            with sqlite3.connect(path) as c:
                c.executescript(SCHEMA)
                c.executemany("insert into pack_meta values (?,?)",meta_for(e,country_code="LK").items())
                c.executemany("insert into localized_place_name values (?,?,?,?)",data)
            validate_sidecar(path,e,data,{1},country_code="LK",name_validator=lambda n:tr.validate(n,"ta"))
            with self.assertRaises(ValueError):validate_sidecar(path,e,data,{1},country_code="IN")

    def test_country_pointer_delta_only(self):
        def country(code,name,kind,layout,file):
            return {"countryCode":code,"countryName":name,"packType":kind,"layout":layout,"enabled":True,
                    "manifestUrl":f"https://github.com/actionanand/localtell-data/releases/download/base-v1/{file}"}
        prior={"schemaVersion":1,"countries":[country("IN","India","state_ut","regions","manifest.json"),
                                                country("LK","Sri Lanka","province","flat","manifest-LK.json"),
                                                country("NP","Nepal","province","flat","manifest-NP.json")]}
        prior["countries"][0]["localizedNamesManifestUrl"]="https://raw.githubusercontent.com/actionanand/localtell-data/master/catalog/localized-names/IN.json"
        result=stage.updated_countries(prior)
        self.assertEqual(result["countries"][0],prior["countries"][0])
        self.assertEqual(result["countries"][2],prior["countries"][2])
        bases=[{"id":c,"version":1,"sha256":"a"*64} for c in stage.PACKS]
        m={"countryCode":"LK","packs":bases}
        candidate={"schemaVersion":1,"countryCode":"LK","packs":[
            {**stage.offer(e,l),"sha256":"b"*64,"compressedBytes":1,"uncompressedBytes":1}
            for e in bases for l in stage.LANGUAGES]}
        self.assertEqual(len(stage.check_delta(m,prior,result,candidate)),18)
        broken=deepcopy(result);broken["countries"][0]["enabled"]=False
        with self.assertRaises(ValueError):stage.check_delta(m,prior,broken,candidate)
        bad=deepcopy(candidate);bad["packs"].pop()
        with self.assertRaises(ValueError):stage.check_delta(m,prior,result,bad)
        bad=deepcopy(candidate);bad["countryCode"]="IN"
        with self.assertRaises(ValueError):stage.check_delta(m,prior,result,bad)

    def test_stale_manifest_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/"manifest.json").write_text("{}")
            with self.assertRaises(ValueError):stage.inputs(p)


if __name__=="__main__":unittest.main()
