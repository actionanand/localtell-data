"""Bangladesh production promotion preserves reviewed payload and fails closed."""
import copy
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts/countries"))

from prepare_bangladesh_release import (load_spec,expected_metadata,logical_payload,validate_db,
    promote_db,canonical_sha,REVIEW_META,PRODUCTION_META,validate_reference,
    load_romanizations,verify_display_names,bilingual_name)
from country_tools import sha256,load_country


class BangladeshReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.source=self.root/"review.db"
        self.pack={"name":"Test Division","districtCodes":["BD-01"],"version":1,
                   "places":1,"geometryRows":1}
        with closing(sqlite3.connect(self.source)) as db:
            db.executescript("""
            CREATE TABLE pack_meta(key TEXT PRIMARY KEY NOT NULL,value TEXT NOT NULL);
            CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT NOT NULL,place_type TEXT NOT NULL,
                admin_level TEXT,sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
            CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER NOT NULL,
                geometry TEXT NOT NULL,FOREIGN KEY(place_id) REFERENCES place(id));
            CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
            INSERT INTO place VALUES(1,'মাইজবাগ','village',NULL,NULL,'Test District','Test Division','BD-A',1.5,1.5);
            INSERT INTO place_geometry VALUES(1,1,'1.0000000,1.0000000;1.0000000,2.0000000;2.0000000,2.0000000;2.0000000,1.0000000;1.0000000,1.0000000');
            INSERT INTO place_geometry_rtree VALUES(1,1,2,1,2);
            """)
            db.executemany("INSERT INTO pack_meta VALUES (?,?)",expected_metadata("BD-A",self.pack,True).items())
            db.commit()
            payload=logical_payload(db)
            self.pack["logicalSha256"]=canonical_sha(payload)
            self.rows=[{"identity":"node:1","placeId":1,"packId":"BD-A",
                        "bengaliName":"মাইজবাগ","romanizedName":"Maijbag",
                        "district":"Test District","placeType":"village","point":[1.5,1.5]}]
            payload["places"][0][1]=bilingual_name(self.rows[0])
            self.pack["productionLogicalSha256"]=canonical_sha(payload)

    def tearDown(self):
        self.temp.cleanup()

    def mutate(self,sql,args=()):
        with closing(sqlite3.connect(self.source)) as db:
            db.execute(sql,args);db.commit()

    def test_release_spec_covers_exact_review(self):
        spec=load_spec()
        self.assertEqual(8,len(spec["packs"]))
        self.assertEqual(64,sum(len(p["districtCodes"]) for p in spec["packs"].values()))
        self.assertEqual(5889,sum(p["settlements"] for p in spec["packs"].values()))
        self.assertEqual(5961,sum(p["places"] for p in spec["packs"].values()))
        self.assertEqual(350,sum(p["geometryRows"] for p in spec["packs"].values()))
        self.assertEqual(289,sum(p["romanizedNames"] for p in spec["packs"].values()))

    def test_romanizations_cover_all_fallback_names_and_preserve_qualifiers(self):
        rows=[row for group in load_romanizations().values() for row in group]
        self.assertEqual(289,len(rows))
        expected={"node:2815723777":"Maijbag (মাইজবাগ)",
                  "way:1427478214":"Loknahar Kharipara (লকনাহাড় খাড়িপাড়া)"}
        for identity,name in expected.items():
            self.assertEqual(name,bilingual_name(next(r for r in rows if r["identity"]==identity)))
        self.assertIn("2 No. Fulhara (২ নং ফুলহারা)",[bilingual_name(r) for r in rows])
        self.assertIn("Dakshin Bedkashi (দক্ষিণ বেদকাশী)",[bilingual_name(r) for r in rows])
        self.assertIn("Uttar Bedkashi (উত্তর বেদকাশী)",[bilingual_name(r) for r in rows])

    def test_promotion_changes_only_approved_name_and_metadata(self):
        before=sha256(self.source)
        target=self.root/"production.db"
        promote_db(self.source,target,"BD-A",self.pack,self.rows)
        self.assertEqual(before,sha256(self.source))
        validate_db(target,"BD-A",self.pack,review=False)
        with closing(sqlite3.connect(target)) as db:
            self.assertEqual(self.pack["productionLogicalSha256"],canonical_sha(logical_payload(db)))
            verify_display_names(db,"BD-A",self.rows,review=False)
            with closing(sqlite3.connect(self.source)) as src:
                original=logical_payload(src)
                changed=logical_payload(db)
                self.assertEqual("Maijbag (মাইজবাগ)",changed["places"][0][1])
                changed["places"][0][1]="মাইজবাগ"
                self.assertEqual(original,changed)
                self.assertEqual(src.execute("SELECT * FROM place_geometry_rtree").fetchall(),
                                 db.execute("SELECT * FROM place_geometry_rtree").fetchall())
            meta=dict(db.execute("SELECT * FROM pack_meta"))
            self.assertNotIn("review_only",meta)
            self.assertEqual(PRODUCTION_META["release_policy"],meta["release_policy"])
        with self.assertRaisesRegex(ValueError,"wrong or incomplete"):
            validate_db(target,"BD-A",self.pack,review=True)


    def test_reject_missing_or_wrong_romanization_identity(self):
        for rows in ([],[{**self.rows[0],"placeId":2}],[{**self.rows[0],"district":"Other"}]):
            with closing(sqlite3.connect(self.source)) as db:
                with self.assertRaises(ValueError):
                    verify_display_names(db,"BD-A",rows,review=True)

    def test_reject_production_name_without_original_or_wrong_romanization(self):
        target=self.root/"production.db"
        promote_db(self.source,target,"BD-A",self.pack,self.rows)
        for name in ("Maijbag","মাইজবাগ","Wrong (মাইজবাগ)"):
            with closing(sqlite3.connect(target)) as db:
                db.execute("UPDATE place SET name=?",(name,))
                db.commit()
                with self.assertRaises(ValueError):
                    verify_display_names(db,"BD-A",self.rows,review=False)
            with self.assertRaisesRegex(ValueError,"logical contents differ"):
                validate_db(target,"BD-A",self.pack,review=False)

    def test_reject_changed_native_name(self):
        self.mutate("UPDATE place SET name='Invented'")
        with self.assertRaisesRegex(ValueError,"logical contents differ"):
            validate_db(self.source,"BD-A",self.pack,review=True)

    def test_reject_changed_geometry(self):
        self.mutate("UPDATE place_geometry SET geometry=REPLACE(geometry,'2.0000000','2.1000000')")
        with self.assertRaisesRegex(ValueError,"logical contents differ"):
            validate_db(self.source,"BD-A",self.pack,review=True)

    def test_reject_changed_coordinates(self):
        self.mutate("UPDATE place SET latitude=1.51")
        with self.assertRaisesRegex(ValueError,"logical contents differ"):
            validate_db(self.source,"BD-A",self.pack,review=True)

    def test_reject_changed_review_metadata(self):
        self.mutate("UPDATE pack_meta SET value='false' WHERE key='review_only'")
        with self.assertRaisesRegex(ValueError,"wrong or incomplete"):
            validate_db(self.source,"BD-A",self.pack,review=True)

    def test_reject_rtree_bounds_not_bound_to_ring(self):
        self.mutate("UPDATE place_geometry_rtree SET min_lat=0")
        with self.assertRaisesRegex(ValueError,"RTree bounds differ"):
            validate_db(self.source,"BD-A",self.pack,review=True)

    def test_reject_wrong_india_manifest(self):
        ref=self.root/"manifest.json";ref.write_text("{}")
        with self.assertRaisesRegex(ValueError,"India manifest changed"):
            validate_reference(ref,self.root)

    def test_generic_bangladesh_build_is_disabled(self):
        bd=ROOT/"config/countries/bangladesh.json"
        conf=load_country(bd,allow_draft=True)
        self.assertFalse(conf["packs"])
        with self.assertRaisesRegex(ValueError,"draft country"):
            load_country(bd)
        conf["status"]="finalized"
        p=self.root/"unsafe.json";p.write_text(json.dumps(conf))
        with self.assertRaisesRegex(ValueError,"dedicated reviewed-candidate"):
            load_country(p,allow_draft=True)

if __name__=="__main__":
    unittest.main()
