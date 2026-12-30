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
    promote_db,canonical_sha,REVIEW_META,PRODUCTION_META,validate_reference)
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
            self.pack["logicalSha256"]=canonical_sha(logical_payload(db))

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

    def test_promotion_changes_metadata_only(self):
        before=sha256(self.source)
        target=self.root/"production.db"
        promote_db(self.source,target,"BD-A",self.pack)
        self.assertEqual(before,sha256(self.source))
        validate_db(target,"BD-A",self.pack,review=False)
        with closing(sqlite3.connect(target)) as db:
            self.assertEqual(self.pack["logicalSha256"],canonical_sha(logical_payload(db)))
            meta=dict(db.execute("SELECT * FROM pack_meta"))
            self.assertNotIn("review_only",meta)
            self.assertEqual(PRODUCTION_META["release_policy"],meta["release_policy"])
        with self.assertRaisesRegex(ValueError,"wrong or incomplete"):
            validate_db(target,"BD-A",self.pack,review=True)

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
