import copy
import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/countries"))
from country_tools import load_country, verified_source, workspace
from country_names import policy_hash
from build_country_geographic_pack import CountryCollector, _prepare, build_province, strict_outer_rings
from discover_country_boundaries import summarize
from inspect_country_boundaries import check_configured_boundaries
from smoke_country import run_smoke

CONFIG = ROOT / "config/countries/nepal.json"


def square(a, b, c, d):
    return [(a,b),(a,d),(c,d),(c,b),(a,b)]


def boundary(name, code, level, ring, osm_id):
    return _prepare({"name":name,"iso":code,"admin_level":level,"place_type":"administrative_boundary",
                     "rings":[ring], "osm_type":"relation","osm_id":osm_id,"tags":{"name":name},"name_source":"name"})


class NepalPipelineTests(unittest.TestCase):
    def test_draft_rejected_for_production(self):
        cfg = load_country(CONFIG)
        cfg["naming"]["bilingualOverrides"] = {}
        cfg["naming"]["excludedNonNames"] = {}
        cfg.update(status="draft",packs=[],requiredPackIds=[],coordinateTests=[],boundaryIdentityOverrides={})
        cfg.pop("sourceSha256",None)
        with tempfile.TemporaryDirectory() as temp:
            draft=Path(temp)/"draft.json"; draft.write_text(json.dumps(cfg))
            with self.assertRaisesRegex(ValueError, "draft country"):
                load_country(draft)
            self.assertEqual([],load_country(draft,allow_draft=True)["packs"])
            self.assertEqual("NP", cfg["countryCode"])
            self.assertEqual("nepal", workspace(cfg).name)
            for script in ("build_country", "validate_country", "package_country", "generate_country_manifest", "run_country_pipeline", "smoke_country"):
                result = subprocess.run([sys.executable, str(ROOT / "scripts/countries" / (script+".py")), "--config", str(draft)],capture_output=True,text=True)
                self.assertNotEqual(0,result.returncode,script)
                self.assertIn("draft country",result.stderr)

    def test_curated_configuration(self):
        cfg=load_country(CONFIG)
        self.assertEqual("finalized",cfg["status"])
        self.assertEqual([14,8,13,11,12,10,9],[len(p["districtCodes"]) for p in cfg["packs"]])
        districts={c for p in cfg["packs"] for c in p["districtCodes"]}
        self.assertEqual(77,len(districts))
        self.assertEqual(districts,set(cfg["boundaryIdentityOverrides"].values()))
        self.assertEqual(77,len(cfg["boundaryIdentityOverrides"]))
        self.assertTrue(all(value=="NP-OSM-R"+key.split(":")[1] for key,value in cfg["boundaryIdentityOverrides"].items()))

    def test_dedicated_workspace(self):
        cfg = load_country(CONFIG, allow_draft=True)
        cfg["workspace"] = "~/localtell-osm-work/countries/sri-lanka"
        with self.assertRaisesRegex(ValueError, "Nepal"):
            workspace(cfg)

    def test_source_checksum_and_pin(self):
        cfg = load_country(CONFIG, allow_draft=True)
        cfg.pop("sourceSha256",None)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = b"synthetic source bytes, not OSM"
            pbf = root / cfg["source"]["fileName"]
            pbf.write_bytes(data)
            checksum = root / cfg["source"]["checksumFileName"]
            checksum.write_text(hashlib.md5(data).hexdigest())
            with patch("country_tools.paths", return_value=(root,root,root,root)):
                self.assertEqual(hashlib.sha256(data).hexdigest(), verified_source(cfg)[1])
                cfg["sourceSha256"] = "0"*64
                with self.assertRaisesRegex(ValueError, "snapshot differs"):
                    verified_source(cfg)
                checksum.write_text("0"*32)
                with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                    verified_source(cfg)

    def test_strict_rings_never_close_missing_ways(self):
        ring = square(0,0,2,2)
        ways = {1:ring[:3],2:ring[2:]}
        self.assertEqual([ring],strict_outer_rings([1,2],ways))
        self.assertEqual([],strict_outer_rings([1,2],{1:ring[:3]}))
        self.assertEqual([],strict_outer_rings([1],ways))
        self.assertEqual([],strict_outer_rings([1,1],ways))

    def test_strict_relation_with_hole_is_unusable(self):
        cfg = load_country(CONFIG, allow_draft=True)
        collector = CountryCollector(cfg, discovery=True)
        collector.ways = {1:square(0,0,4,4),2:square(1,1,2,2)}
        relation = SimpleNamespace(id=10,tags={"name":"Test","boundary":"administrative","admin_level":"4","type":"boundary"},
                                   members=[SimpleNamespace(type="w",ref=1,role="outer"),SimpleNamespace(type="w",ref=2,role="inner")])
        collector.relation(relation)
        self.assertEqual([],collector.relation_features[0]["rings"])
        self.assertIn("inner rings",collector.relation_features[0]["geometry_issue"])

    def test_discovery_reports_parent_candidates_and_duplicates(self):
        cfg = load_country(CONFIG, allow_draft=True)
        province = boundary("Example province","NP-X","4",square(0,0,4,4),100)
        district = boundary("Example district",None,"6",square(1,1,2,2),101)
        duplicate = boundary("Duplicate","NP-X","4",square(10,10,12,12),102)
        report = summarize([province,district,duplicate],cfg)
        self.assertEqual({"4":2,"6":1}, report["countsByAdminLevel"])
        row = next(x for x in report["boundaries"] if x["osmId"] == 101)
        self.assertEqual([100], [x["osmId"] for x in row["parentCandidates"]])
        self.assertIsNone(row["configuredCode"])
        self.assertTrue(report["boundaries"][0]["duplicateCodeAtLevel"])

    def test_discovery_includes_country_and_ward_without_name(self):
        cfg = load_country(CONFIG, allow_draft=True)
        for level in ("2","9"):
            feature = CountryCollector.feature_tags({"boundary":"administrative","admin_level":level}, cfg, discovery=True)
            self.assertIsNotNone(feature)
            self.assertIsNone(feature["name"])

    def fixture(self):
        cfg = load_country(CONFIG, allow_draft=True)
        cfg["naming"]["bilingualOverrides"] = {}
        cfg["naming"]["excludedNonNames"] = {}
        cfg.update(boundaryIdentityOverrides={},status="finalized", expectedPackCount=1, expectedDistrictCount=1, sourceSha256="a"*64,
                   requiredPackIds=["NP-X"], packs=[{"id":"NP-X","name":"Example province","boundaryCode":"NP-X","districtCodes":["NP-XD"],"displayOrder":1,"packVersion":1,"enabled":True}],
                   coordinateTests=[{"lat":1.5,"lon":1.5,"expectedPackId":"NP-X","expectedDistrict":"Example district"},{"lat":9,"lon":9,"expectedPackId":None}])
        features = [boundary("Example province","NP-X","4",square(0,0,4,4),100),boundary("Example district","NP-XD","6",square(1,1,2,2),101),
                    _prepare({"name":"Example place","name_source":"name","place_type":"village","admin_level":None,"iso":None,"rings":[],"point":(1.5,1.5)})]
        return cfg,features

    def test_unusable_configured_boundary_rejected(self):
        cfg,features = self.fixture()
        features[1]["geometry_issue"] = "inner rings unsupported by schema-v3"
        with self.assertRaises(SystemExit):
            check_configured_boundaries(features,cfg)

    def test_fixture_build_validate_and_smoke(self):
        cfg,features = self.fixture()
        with tempfile.TemporaryDirectory() as temp:
            tmp = Path(temp)
            p = tmp / "config.json"; p.write_text(json.dumps(cfg))
            self.assertEqual("finalized",load_country(p)["status"])
            check_configured_boundaries(features,cfg)
            db = tmp / "NP-X.db"
            build_province(features,db,cfg["packs"][0],cfg)
            with sqlite3.connect(db) as conn:
                self.assertEqual(("Example district","NP-X",None),conn.execute("SELECT district,state_code,sub_district FROM place WHERE name='Example place'").fetchone())
            cmd = [sys.executable,str(ROOT/"scripts/countries/validate_country_pack.py"),str(db),
                   "--id","NP-X","--name","Example province","--version","1","--boundary","NP-X",
                   "--boundary-level","4","--district-level","6","--district-code","NP-XD","--country-code","NP",
                   "--country-name","Nepal","--pack-type","province","--subdistrict-level","","--source-sha256","a"*64,"--naming-policy",policy_hash(cfg)]
            result = subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(0,result.returncode,result.stderr)
            with patch("smoke_country.paths", return_value=(tmp,tmp,tmp,tmp)):
                run_smoke(cfg)
                bad=copy.deepcopy(cfg)
                bad["coordinateTests"][0]["expectedDistrict"]="Wrong"
                with self.assertRaisesRegex(ValueError,"incorrect district"):
                    run_smoke(bad)

if __name__ == "__main__":
    unittest.main()
