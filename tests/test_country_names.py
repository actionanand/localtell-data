import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/countries"))
from country_names import choose, is_latin, policy_hash, validate_db_names, apply_override, write_report, bilingual_label, exclude_non_names, validate_config
from country_tools import load_country
from build_country_geographic_pack import CountryCollector

CONFIG = ROOT / "config/countries/nepal.json"


class CountryNamingTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_country(CONFIG)
        self.keys = self.cfg["naming"]["settlement"]

    def test_priority_and_bad_english_tag(self):
        self.assertEqual(("Birgunj", "name:en"), choose({"name":"वीरगञ्ज","name:en":"Birgunj","int_name":"Birganj"}, self.keys)[:2])
        self.assertEqual(("Kavre", "int_name"), choose({"name":"काभ्रे","name:en":"काभ्रे","int_name":"Kavre"}, self.keys)[:2])
        self.assertEqual(("Kaski", "name"), choose({"name":"Kaski"}, self.keys)[:2])
        self.assertEqual(("Ramgram", "official_name:en"), choose({"name":"रामग्राम","official_name:en":"Ramgram"}, self.keys)[:2])
        self.assertEqual(("रामग्राम", "unresolved"), choose({"name":"रामग्राम"}, self.keys)[:2])
        self.assertEqual(("Chaurpani चौरपानी", "unresolved"), choose({"name":"Chaurpani चौरपानी"}, self.keys)[:2])
        self.assertFalse(is_latin("काभ्रे"))
        self.assertFalse(is_latin("Latin தமிழ்"))
        self.assertFalse(is_latin("123"))
        self.assertFalse(is_latin("Hans Pokhari ६६७"))
        self.assertTrue(is_latin("São Paulo"))

    def test_reviewed_override_must_exist_in_source(self):
        collector = CountryCollector(self.cfg)
        feature = collector.feature_tags({"name":"Chaurpani चौरपानी","place":"village"}, self.cfg)
        feature = collector.identify(feature, "node", 5984598655)
        self.assertEqual("Chaurpani", feature["name"])
        self.assertEqual("reviewed:name", feature["name_source"])
        feature = collector.feature_tags({"name":"Different","place":"village"}, self.cfg)
        with self.assertRaisesRegex(ValueError, "absent from pinned source"):
            collector.identify(feature, "node", 5984598655)

    def test_unresolved_report_retains_source_and_coordinates(self):
        feature = CountryCollector.feature_tags({"name":"रामग्राम","place":"town"}, self.cfg)
        feature.update(osm_type="node", osm_id=1, point=(27.1,83.2))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "NP-P1.db"
            write_report(path, self.cfg["packs"][0], self.cfg, [feature])
            report = json.loads((path.parent / "naming-review-NP-P1.json").read_text())
            self.assertEqual(1, report["counts"]["unresolved"])
            self.assertEqual("रामग्राम", report["unresolved"][0]["sourceTags"]["name"])
            self.assertEqual([27.1,83.2], report["unresolved"][0]["coordinates"])

    def test_old_and_non_latin_db_rejected(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE pack_meta(key TEXT,value TEXT)")
            db.execute("CREATE TABLE place(name TEXT,sub_district TEXT,district TEXT,state TEXT)")
            db.execute("INSERT INTO place VALUES ('Example',NULL,'District','Province')")
            with self.assertRaisesRegex(ValueError,"stale"):
                validate_db_names(db, policy_hash(self.cfg))
            db.execute("INSERT INTO pack_meta VALUES ('naming_policy',?)",(policy_hash(self.cfg),))
            validate_db_names(db, policy_hash(self.cfg))
            db.execute("UPDATE place SET district='रामग्राम'")
            with self.assertRaisesRegex(ValueError,"district"):
                validate_db_names(db, policy_hash(self.cfg))

    def test_bilingual_fallback_preserves_source_and_leaves_english_unchanged(self):
        collector = CountryCollector(self.cfg)
        source = "सौमुरे गाउँ"
        feature = collector.feature_tags({"name":source, "place":"village"}, self.cfg)
        feature = collector.identify(feature, "node", 10873361315)
        self.assertEqual("Saumure Gaun (सौमुरे गाउँ)", feature["name"])
        self.assertEqual("reviewed:bilingual:ai-romanization", feature["name_source"])
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            collector.identify(collector.feature_tags({"name":source,"name:en":"Existing English","place":"village"}, self.cfg), "node", 10873361315)
        unchanged = collector.identify(collector.feature_tags({"name":source,"name:en":"Existing English","place":"village"}, self.cfg), "node", 100)
        self.assertEqual("Existing English", unchanged["name"])

    def test_bilingual_validator_accepts_only_exact_reviewed_name_and_coordinates(self):
        import copy
        cfg = copy.deepcopy(self.cfg)
        entry = cfg["naming"]["bilingualOverrides"]["node:10873361315"]
        cfg["naming"]["bilingualOverrides"] = {"node:10873361315": entry}
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE pack_meta(key TEXT,value TEXT)")
            db.executemany("INSERT INTO pack_meta VALUES (?,?)", [("naming_policy",policy_hash(cfg)),("pack_id",entry["packId"])])
            db.execute("CREATE TABLE place(name TEXT,sub_district TEXT,district TEXT,state TEXT,place_type TEXT,latitude REAL,longitude REAL,state_code TEXT)")
            db.execute("INSERT INTO place VALUES (?,NULL,'District','Province',?,?,?,?)", (bilingual_label(entry),entry["placeType"],*entry["coordinates"],entry["packId"]))
            validate_db_names(db, policy_hash(cfg), cfg)
            db.execute("UPDATE place SET latitude = latitude + 0.001")
            with self.assertRaisesRegex(ValueError, "unresolved"):
                validate_db_names(db,policy_hash(cfg),cfg)
            db.execute("UPDATE place SET latitude = ?", (entry["coordinates"][0],))
            db.execute("UPDATE place SET district = 'सौमुरे गाउँ'")
            with self.assertRaisesRegex(ValueError,"district"):
                validate_db_names(db, policy_hash(cfg), cfg)
            db.execute("UPDATE place SET district='District'")
            db.execute("DELETE FROM place")
            with self.assertRaisesRegex(ValueError, "missing or duplicate"):
                validate_db_names(db, policy_hash(cfg), cfg)

    def test_bilingual_report_counts_approved_label(self):
        feature = CountryCollector.feature_tags({"name":"सौमुरे गाउँ","place":"village"}, self.cfg)
        feature = CountryCollector(self.cfg).identify(feature, "node", 10873361315)
        feature["point"] = (27.8569483, 84.7328764)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "NP-P4.db"
            write_report(path,self.cfg["packs"][3],self.cfg,[feature])
            report=json.loads((path.parent / "naming-review-NP-P4.json").read_text())
            self.assertEqual([],report["unresolved"])
            self.assertEqual(1,report["counts"]["reviewed:bilingual:ai-romanization"])
            self.assertEqual("Saumure Gaun (सौमुरे गाउँ)", report["bilingual"][0]["name"])

    def test_exclusions_are_exact_and_audited(self):
        from copy import deepcopy
        entries = self.cfg["naming"]["excludedNonNames"]
        collector = CountryCollector(self.cfg)
        features = []
        for identity, entry in entries.items():
            feature = collector.feature_tags({"name":entry["originalName"],"place":"locality"}, self.cfg)
            feature["point"] = tuple(entry["coordinates"])
            features.append(collector.identify(feature, "node", int(identity.split(":")[1])))
        normal = collector.identify(collector.feature_tags({"name":"Surkhang","place":"hamlet"}, self.cfg), "node", 1)
        pack = self.cfg["packs"][3]
        retained, excluded = exclude_non_names(features+[normal],pack,self.cfg)
        self.assertEqual([normal],retained)
        self.assertEqual(2,len(excluded))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "NP-P4.db"
            write_report(path,pack,self.cfg,retained,excluded)
            report = json.loads((path.parent / "naming-review-NP-P4.json").read_text())
            self.assertEqual(excluded,report["excludedNonNames"])
            self.assertEqual(1,report["total"])
        with self.assertRaisesRegex(ValueError,"missing reviewed"):
            exclude_non_names(features[:1],pack,self.cfg)
        for updates in ({"name":"Valid name"}, {"point":(0,0)}, {"place_type":"village"}, {"name_source":"name:en"}):
            changed = [dict(features[0],**updates),features[1]]
            with self.assertRaisesRegex(ValueError,"no longer matches"):
                exclude_non_names(changed,pack,self.cfg)
        with self.assertRaisesRegex(ValueError,"no longer matches"):
            exclude_non_names(features,self.cfg["packs"][0],self.cfg)
        invalid = deepcopy(self.cfg)
        invalid["naming"]["excludedNonNames"]["node:11677633904"]["originalName"] = "Valid name"
        with self.assertRaisesRegex(ValueError,"invalid non-name"):
            validate_config(invalid)

    def test_excluded_coordinates_resolve_to_real_nearby_place(self):
        from copy import deepcopy
        from build_country_geographic_pack import build_province, _prepare
        from smoke_country import lookup
        cfg = deepcopy(self.cfg)
        cfg["naming"]["bilingualOverrides"] = {}
        pack = dict(cfg["packs"][3], districtCodes=["NP-TEST"])
        ring = [(28,83),(28,85),(30,85),(30,83),(28,83)]
        features = [
            _prepare({"name":"Gandaki","place_type":"administrative_boundary","admin_level":"4","iso":pack["boundaryCode"],"rings":[ring],"name_source":"name"}),
            _prepare({"name":"Mustang","place_type":"administrative_boundary","admin_level":"6","iso":"NP-TEST","rings":[ring],"name_source":"name"}),
            _prepare({"name":"Verified fixture locality","place_type":"village","point":(28.9,83.9),"rings":[],"name_source":"name"}),
        ]
        for identity, entry in cfg["naming"]["excludedNonNames"].items():
            collector = CountryCollector(cfg)
            feature = collector.feature_tags({"name":entry["originalName"],"place":"locality"},cfg)
            feature.update(point=tuple(entry["coordinates"]),rings=[])
            features.append(_prepare(collector.identify(feature,"node",int(identity.split(":")[1]))))
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "NP-P4.db"
            self.assertEqual(3,build_province(features,db,pack,cfg))
            for entry in cfg["naming"]["excludedNonNames"].values():
                lat,lon = entry["coordinates"]
                result = lookup(db,{"lat":lat,"lon":lon})
                self.assertEqual("Verified fixture locality",result["name"])
                self.assertEqual("Mustang",result["district"])
                self.assertEqual("nearest_place_fallback",result["resolution_method"])
                self.assertGreater(float(result["distance_metres"]),0)
            self.assertEqual("outside_pack",lookup(db,{"lat":27,"lon":82})["resolution_method"])

    def test_legacy_sri_lanka_settlement_unchanged(self):
        lk = load_country()
        tags = {"name":"Local Name","name:en":"English Name","place":"village"}
        self.assertEqual("Local Name", CountryCollector.feature_tags(tags, lk)["name"])

if __name__ == "__main__":
    unittest.main()
