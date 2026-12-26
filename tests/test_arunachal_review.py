import gzip
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from apply_arunachal_review import run, FOREIGN
from audit_india_names import COLUMNS, sha256


class ArunachalReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = self.root / "source.db"
        self.records = [
            (1, "郎塔", "village", None, "Etalin Circle", FOREIGN),
            (2, "English", "village", None, "Etalin Circle", FOREIGN),
            (3, "未核实", "locality", None, "Etalin Circle", "Dibang Valley"),
            (4, "Arunachal Pradesh", "administrative_boundary", "4", None, None),
            (5, "Dibang Valley", "administrative_boundary", "5", None, None),
            (6, "Etalin Circle", "administrative_boundary", "6", None, "Dibang Valley"),
            (2356, FOREIGN, "administrative_boundary", "5", "Etalin Circle", FOREIGN),
        ]
        self.records = [dict(zip(COLUMNS, r + ("Arunachal Pradesh", "IN-AR", 28.5, 95.5))) for r in self.records]
        with sqlite3.connect(self.db) as conn:
            conn.executescript("""
            CREATE TABLE pack_meta (key TEXT PRIMARY KEY, value TEXT);
            INSERT INTO pack_meta VALUES ('schema_version','3'),('pack_id','AR'),('pack_version','3'),('pack_name','Arunachal Pradesh');
            CREATE TABLE place (id INTEGER PRIMARY KEY, name TEXT, place_type TEXT, admin_level TEXT,
              sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
            CREATE TABLE place_geometry (id INTEGER PRIMARY KEY, place_id INTEGER REFERENCES place(id), geometry TEXT);
            CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
            """)
            conn.executemany("INSERT INTO place VALUES (?,?,?,?,?,?,?,?,?,?)", [tuple(r.values()) for r in self.records])
            for i in [4, 5, 6, 2356]:
                conn.execute("INSERT INTO place_geometry VALUES (?,?,?)", (i,i,"28,95;28,96;29,96;29,95;28,95"))
                conn.execute("INSERT INTO place_geometry_rtree VALUES (?,28,29,95,96)", (i,))
        archive = self.root / "AR.db.gz"
        archive.write_bytes(gzip.compress(self.db.read_bytes()))
        self.checksum = sha256(archive)
        (self.root / "manifest.json").write_text(json.dumps({"schemaVersion":2,"packs":[
            {"id":"AR","version":3,"sha256":self.checksum,"compressedBytes":archive.stat().st_size,
             "uncompressedBytes":self.db.stat().st_size}]}))
        self.mapping = {"packId":"AR","sourceVersion":3,"sourceSha256":self.checksum,
                        "expectedRecords":7,"reviewOnly":True,"removeBoundary":self.records[-1],
                        "districtReferences":{"Dibang Valley":"https://dibangvalley.nic.in/administrative-setup/"},
                        "districtChanges":[{"original":r,"district":"Dibang Valley","districtId":5,"circleId":6}
                                           for r in self.records[:2]],
                        "nameChanges":[{"original":self.records[0],"name":"Londa","source":{
                            "tags":{"name":"郎塔","name:en":"Londa"},"lat":28.5,"lon":95.5,
                            "officialReference":"https://eastkameng.nic.in/village-panchayats/"}}]}

    def apply(self):
        path = self.root / "mapping.json"
        path.write_text(json.dumps(self.mapping))
        return run(self.root, path, self.root/"review")

    def test_review_only_and_protected_names(self):
        report = self.apply()
        self.assertEqual(report["pendingRecords"], 1)
        self.assertEqual(report["districtChanges"], 2)
        self.assertEqual(report["removedGeometryCount"], 1)
        self.assertFalse(report["releaseReady"])
        self.assertEqual(sha256(self.root/"AR.db.gz"), self.checksum)
        self.assertFalse((self.root/"review/manifest.json").exists())
        self.assertFalse((self.root/"review/AR.db.gz").exists())
        with sqlite3.connect(self.root/"review/AR-review.db") as conn:
            self.assertEqual(conn.execute("SELECT name,district FROM place WHERE id<4 ORDER BY id").fetchall(),
                             [("Londa","Dibang Valley"),("English","Dibang Valley"),("未核实","Dibang Valley")])
            self.assertEqual(conn.execute("SELECT id FROM place_geometry ORDER BY id").fetchall(), [(4,),(5,),(6,)])
            self.assertEqual(conn.execute("SELECT id FROM place_geometry_rtree ORDER BY id").fetchall(), [(4,),(5,),(6,)])

    def test_reject_english_replacement(self):
        self.mapping["nameChanges"][0]["original"] = self.records[1]
        with self.assertRaisesRegex(ValueError, "Protected existing name"):
            self.apply()
        self.assertFalse((self.root/"review").exists())

    def test_retain_verified_mixed_suffix(self):
        # Rebuild the synthetic baseline with a mixed-script settlement.
        self.records[2]["name"] = "皮鲁 Pistana"
        with sqlite3.connect(self.db) as conn:
            conn.execute("UPDATE place SET name=? WHERE id=3", ("皮鲁 Pistana",))
        archive = self.root / "AR.db.gz"
        archive.write_bytes(gzip.compress(self.db.read_bytes()))
        self.mapping["sourceSha256"] = sha256(archive)
        manifest_path = self.root / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["packs"][0].update(sha256=sha256(archive), compressedBytes=archive.stat().st_size,
                                    uncompressedBytes=self.db.stat().st_size)
        manifest_path.write_text(json.dumps(manifest))
        self.mapping["nameChanges"].append({"original":self.records[2],"name":"Pistana",
            "source":{"method":"retain-verified-latin-suffix","confirmedName":"Pistana",
                      "officialReference":"https://example.gov.in/villages"}})
        report = self.apply()
        self.assertEqual(report["pendingRecords"], 0)
        with sqlite3.connect(self.root / "review/AR-review.db") as conn:
            self.assertEqual(conn.execute("SELECT name FROM place WHERE id=3").fetchone(), ("Pistana",))

    def reviewed_evidence(self):
        from review_arunachal_pmgsy import BLOB, SOURCE
        self.mapping["nameChanges"][0]["source"].update(
            method="reviewed-indian-name", confirmedName="Londa",
            osmType="node", osmId=123, osmAliasTag="name:en", osmAlias="Londa",
            identityNote="Reviewed exact alias and matching independent reference",
            pmgsyCorroboration={"reference":SOURCE,"datasetGitBlob":BLOB,
                "HAB_ID":"123","HAB_NAME":"Londa","lat":28.5,"lon":95.5,
                "distance_metres":0})

    def test_reviewed_indian_name(self):
        self.reviewed_evidence()
        self.assertEqual(self.apply()["nameChanges"], 1)

    def test_reviewed_indian_name_rejects_bad_distance(self):
        self.reviewed_evidence()
        self.mapping["nameChanges"][0]["source"]["pmgsyCorroboration"]["distance_metres"] = 1
        with self.assertRaisesRegex(ValueError, "Unverified Indian name evidence"):
            self.apply()

    def test_reviewed_indian_name_requires_identity(self):
        self.reviewed_evidence()
        self.mapping["nameChanges"][0]["source"]["osmAlias"] = "Different"
        with self.assertRaisesRegex(ValueError, "Missing exact OSM Latin alias"):
            self.apply()

    def test_crosswalk_identity(self):
        self.reviewed_evidence()
        source = self.mapping["nameChanges"][0]["source"]
        source["crosswalk"] = {"reference":"https://example.org/crosswalk",
            "originalName":"郎塔","confirmedName":"Londa","lat":28.5,"lon":95.5}
        self.assertEqual(self.apply()["nameChanges"], 1)

    def gazetteer_evidence(self):
        source = self.mapping["nameChanges"][0]["source"]
        source.update(method="reviewed-gazetteer-name", confirmedName="Londa",
                      osmType="node", osmId=123, identityKind="exact-osm-alias",
                      identityNote="Exact alias and independent gazetteer",
                      reference="https://www.geonames.org/123/",
                      gazetteer={"countryCode":"IN","admin1Code":"30","featureCode":"PPL",
                                 "geonameId":"123","asciiName":"Londa","lat":28.5,
                                 "lon":95.5,"distance_metres":0})

    def test_gazetteer_alias(self):
        self.gazetteer_evidence()
        self.assertEqual(self.apply()["nameChanges"], 1)

    def test_gazetteer_wrong_distance(self):
        self.gazetteer_evidence()
        self.mapping["nameChanges"][0]["source"]["gazetteer"]["distance_metres"] = 99
        with self.assertRaisesRegex(ValueError, "Unverified gazetteer evidence"):
            self.apply()

    def test_gazetteer_historical_name(self):
        self.gazetteer_evidence()
        source = self.mapping["nameChanges"][0]["source"]
        source.update(identityKind="reviewed-historical-name",
                      additionalReference="https://example.org/history")
        source["tags"].pop("name:en")
        self.assertEqual(self.apply()["nameChanges"], 1)

    def history_evidence(self):
        source = self.mapping["nameChanges"][0]["source"]
        ref = "https://api.openstreetmap.org/api/0.6/node/123/history"
        source.update(method="reviewed-osm-history-name", confirmedName="Londa",
                      osmType="node", osmId=123, historyReference=ref,
                      reference="https://example.org/map", additionalReference="https://example.org/catalog",
                      identityNote="Independent map and catalog confirm historical name",
                      historicalVersions=[
                          {"osmType":"node", "osmId":123, "version":str(v), "source":ref,
                           "names":{"name":"Londa"}, "latitude":"28.5", "longitude":"95.5"}
                          for v in (1,2)])

    def test_history_name(self):
        self.history_evidence()
        self.assertEqual(self.apply()["nameChanges"], 1)

    def test_history_rejects_moved_object(self):
        self.history_evidence()
        self.mapping["nameChanges"][0]["source"]["historicalVersions"][0]["latitude"] = "28.6"
        with self.assertRaisesRegex(ValueError, "Historical name or coordinates mismatch"):
            self.apply()

    def test_history_rejects_conflicting_name(self):
        self.history_evidence()
        self.mapping["nameChanges"][0]["source"]["historicalVersions"][0]["names"]["name"] = "Other"
        with self.assertRaisesRegex(ValueError, "Historical name or coordinates mismatch"):
            self.apply()

    def approximate_evidence(self):
        from apply_arunachal_review import LGD_REFERENCE, LGD_SHA256
        from review_arunachal_pmgsy import BLOB, SOURCE
        change = self.mapping["nameChanges"][0]
        change["name"] = "Approximate nearby: Londa"
        change["source"] = {
            "method": "reviewed-approximate-nearby", "reference": LGD_REFERENCE,
            "nearbyName": "Londa", "exactIdentityVerified": False,
            "identityNote": "Verified nearby name, not an exact settlement identity",
            "lgd": {"reference": LGD_REFERENCE, "sha256": LGD_SHA256,
                    "stateCode": "12", "villageCode": "123", "villageName": "Londa",
                    "district": "Dibang Valley", "subdistrict": "Etalin Circle"},
            "pmgsyCorroboration": {"reference": SOURCE, "datasetGitBlob": BLOB,
                    "HAB_ID": "123", "HAB_NAME": "Londa", "lat": 28.5,
                    "lon": 95.5, "distance_metres": 0},
            "additionalEvidence": {"kind": "bharatmaps-marker",
                    "reference": "https://bharatmaps.gov.in/BharatMapsMVC/Home/Map",
                    "name": "Londa", "lat": 28.5, "lon": 95.5, "distance_metres": 0},
        }
        return change

    def test_approximate_display_and_count_separate(self):
        self.approximate_evidence()
        report = self.apply()
        self.assertEqual(report["approximateNameChanges"], 1)
        self.assertEqual(report["exactNameChanges"], 0)
        self.assertEqual(report["pendingRecords"], 1)
        self.assertEqual(report["identityReviewPendingRecords"], 2)
        self.assertFalse(report["releaseReady"])
        with sqlite3.connect(self.root / "review/AR-review.db") as conn:
            self.assertEqual(conn.execute("SELECT name FROM place WHERE id=1").fetchone(),
                             ("Approximate nearby: Londa",))
            self.assertEqual(conn.execute("SELECT name FROM place WHERE id=2").fetchone(),
                             ("English",))

    def test_approximate_rejects_unqualified_name(self):
        self.approximate_evidence()["name"] = "Londa"
        with self.assertRaisesRegex(ValueError, "Unverified approximate nearby evidence"):
            self.apply()

    def test_approximate_rejects_over_distance(self):
        evidence = self.approximate_evidence()["source"]["pmgsyCorroboration"]
        from review_arunachal_pmgsy import metres
        evidence["lat"] = 28.502
        evidence["distance_metres"] = metres(28.5, 95.5, 28.502, 95.5)
        with self.assertRaisesRegex(ValueError, "Unverified approximate nearby evidence"):
            self.apply()

    def test_approximate_rejects_district_conflict(self):
        self.approximate_evidence()["source"]["lgd"]["district"] = "Upper Siang"
        with self.assertRaisesRegex(ValueError, "Unverified approximate nearby evidence"):
            self.apply()

    def conflict_evidence(self):
        change = self.approximate_evidence()
        source = change["source"]
        source["method"] = "reviewed-approximate-admin-conflict"
        source["lgd"]["district"] = "Upper Siang"
        source["userApprovedApproximateConflict"] = True
        source["administrativeConflict"] = {
            "originalDistrict": "Dibang Valley", "originalSubdistrict": "Etalin Circle",
            "lgdDistrict": "Upper Siang", "lgdSubdistrict": "Etalin Circle"}
        change["name"] = "Approximate nearby: Londa (Upper Siang)"
        return change

    def test_explicit_admin_conflict_preserves_original_district(self):
        change = self.conflict_evidence()
        report = self.apply()
        self.assertEqual(report["approximateNames"][0]["administrativeConflict"],
                         change["source"]["administrativeConflict"])
        with sqlite3.connect(self.root / "review/AR-review.db") as conn:
            self.assertEqual(conn.execute("SELECT name,district FROM place WHERE id=1").fetchone(),
                             (change["name"], "Dibang Valley"))

    def test_explicit_admin_conflict_requires_approval(self):
        self.conflict_evidence()["source"]["userApprovedApproximateConflict"] = False
        with self.assertRaisesRegex(ValueError, "Invalid explicit administrative conflict"):
            self.apply()

    def test_explicit_admin_conflict_requires_correct_evidence(self):
        self.conflict_evidence()["source"]["administrativeConflict"]["lgdDistrict"] = "Other"
        with self.assertRaisesRegex(ValueError, "Invalid explicit administrative conflict"):
            self.apply()

    def test_explicit_admin_conflict_requires_district_label(self):
        self.conflict_evidence()["name"] = "Approximate nearby: Londa"
        with self.assertRaisesRegex(ValueError, "Unverified approximate nearby evidence"):
            self.apply()

    def aguli_context_evidence(self):
        change = self.approximate_evidence()
        row = dict(self.records[2], id=1969, sub_district="Anini Circle")
        with sqlite3.connect(self.db) as conn:
            conn.execute("UPDATE place SET id=1969, sub_district='Anini Circle' WHERE id=3")
        archive = self.root / "AR.db.gz"
        archive.write_bytes(gzip.compress(self.db.read_bytes()))
        checksum = sha256(archive)
        self.mapping["sourceSha256"] = checksum
        manifest_path = self.root / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["packs"][0].update(sha256=checksum, compressedBytes=archive.stat().st_size,
                                    uncompressedBytes=self.db.stat().st_size)
        manifest_path.write_text(json.dumps(manifest))
        change.update(original=row, name="Approximate nearby: Aguli")
        source = change["source"]
        source.update(method="reviewed-approximate-panchayat-context", nearbyName="Aguli",
                      userApprovedApproximateContext=True)
        source["lgd"].update(villageCode="265950", villageName="Aguli", subdistrict="Anini")
        source["pmgsyCorroboration"].update(HAB_ID="15852", HAB_NAME="Aguli")
        source["additionalEvidence"] = {
            "kind": "panchayat-and-bhuvan-school-context",
            "reference": "https://dibangvalley.nic.in/mipi-anini-alinye-panchayat/",
            "schoolReference": "https://dibangvalley.nic.in/public-utility-category/schools/",
            "mapReference": "https://bhuvan-app1.nrsc.gov.in/bhuvan2d/bhuvan/bhuvan2d.php",
            "panchayat": "Matoli", "schoolLabel": "Government 4 School Matoli",
            "villageName": "Aguli", "villageLocationVerified": False}
        return change

    def test_aguli_approved_context_only(self):
        self.aguli_context_evidence()
        report = self.apply()
        self.assertEqual(report["approximateNameChanges"], 1)
        self.assertTrue(report["approximateNames"][0]["contextOnly"])
        self.assertFalse(report["approximateNames"][0]["exactIdentityVerified"])
        self.assertFalse(report["releaseReady"])

    def test_aguli_context_requires_explicit_approval(self):
        self.aguli_context_evidence()["source"]["userApprovedApproximateContext"] = False
        with self.assertRaisesRegex(ValueError, "Invalid explicit panchayat context"):
            self.apply()

    def test_aguli_context_cannot_claim_village_location(self):
        self.aguli_context_evidence()["source"]["additionalEvidence"]["villageLocationVerified"] = True
        with self.assertRaisesRegex(ValueError, "Invalid contextual nearby evidence"):
            self.apply()

    def bhuvan_address_evidence(self):
        change = self.approximate_evidence()
        source = change["source"]
        source.update(method="reviewed-approximate-bhuvan-address",
                      userApprovedApproximateAddress=True)
        source["additionalEvidence"] = {
            "kind": "bhuvan-reverse-address",
            "reference": "https://bhuvan-app1.nrsc.gov.in/bhuvan2d/bhuvan/bhuvan2d.php",
            "addressName": "Londa", "district": "Dibang Valley", "subdistrict": "Etalin",
            "queryLat": 28.5, "queryLon": 95.5,
            "screenshot": "1-bhuvan-review.png", "screenshotSha256": "a" * 64,
            "villageLocationVerified": False}
        source["administrativeReview"] = {
            "originalDistrict": "Dibang Valley", "originalSubdistrict": "Etalin Circle",
            "lgdDistrict": "Dibang Valley", "lgdSubdistrict": "Etalin Circle",
            "bhuvanDistrict": "Dibang Valley", "bhuvanSubdistrict": "Etalin"}
        return change

    def test_bhuvan_address_approximate_only(self):
        self.bhuvan_address_evidence()
        report = self.apply()
        self.assertEqual(report["approximateNameChanges"], 1)
        self.assertTrue(report["approximateNames"][0]["contextOnly"])
        self.assertFalse(report["approximateNames"][0]["exactIdentityVerified"])

    def test_bhuvan_address_requires_approval(self):
        self.bhuvan_address_evidence()["source"]["userApprovedApproximateAddress"] = False
        with self.assertRaisesRegex(ValueError, "Invalid explicit Bhuvan address review"):
            self.apply()

    def test_bhuvan_address_rejects_unreviewed_name(self):
        self.bhuvan_address_evidence()["source"]["additionalEvidence"]["addressName"] = "Other"
        with self.assertRaisesRegex(ValueError, "Unverified approximate nearby evidence"):
            self.apply()

    def test_bhuvan_address_rejects_wrong_coordinate(self):
        self.bhuvan_address_evidence()["source"]["additionalEvidence"]["queryLat"] = 29.0
        with self.assertRaisesRegex(ValueError, "Invalid contextual Bhuvan evidence"):
            self.apply()

    def test_bhuvan_address_rejects_cross_district(self):
        source = self.bhuvan_address_evidence()["source"]
        source["additionalEvidence"]["district"] = "Upper Siang"
        source["administrativeReview"]["bhuvanDistrict"] = "Upper Siang"
        with self.assertRaisesRegex(ValueError, "Invalid explicit Bhuvan address review"):
            self.apply()

    def test_bhuvan_address_circle_difference_requires_approval(self):
        source = self.bhuvan_address_evidence()["source"]
        source["lgd"]["subdistrict"] = "Anini"
        source["administrativeReview"]["lgdSubdistrict"] = "Anini"
        with self.assertRaisesRegex(ValueError, "Invalid explicit Bhuvan address review"):
            self.apply()

    def test_approximate_rejects_second_source_conflict(self):
        self.approximate_evidence()["source"]["additionalEvidence"]["name"] = "Other"
        with self.assertRaisesRegex(ValueError, "Invalid Bharatmaps nearby evidence"):
            self.apply()

    def test_approximate_accepts_soi_named_polygon_evidence(self):
        from apply_arunachal_review import SOI_REFERENCE
        source = self.approximate_evidence()["source"]
        source["additionalEvidence"] = {"kind": "soi-polygon", "reference": SOI_REFERENCE,
                                       "name": "Londa", "villageCode": "123", "distance_metres": 20}
        self.assertEqual(self.apply()["approximateNameChanges"], 1)

    def test_reject_wrong_circle(self):
        self.mapping["districtChanges"][0]["circleId"] = 99
        with self.assertRaisesRegex(ValueError, "Circle/state"):
            self.apply()

    def test_reject_partial_district_review(self):
        self.mapping["districtChanges"].pop()
        with self.assertRaisesRegex(ValueError, "exactly"):
            self.apply()


if __name__ == "__main__":
    unittest.main()
