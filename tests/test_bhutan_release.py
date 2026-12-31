import sqlite3
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import closing

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts/countries"))
from prepare_bhutan_release import (DESIGNATION, load_review, metadata, promote,
    read_db, refs, files, PRODUCTION_META, REVIEW_KEYS)
from stage_bhutan_followup import snapshot, summary

CODE = "BT-13"
NAME = "Haa District"


class BhutanReleaseTest(unittest.TestCase):
    def fixture(self, path):
        review = {"changedPacks": [], "databases": {}}
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
                CREATE TABLE pack_meta(key TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE place(id INTEGER PRIMARY KEY, name TEXT, place_type TEXT, admin_level TEXT,
                    sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
                CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
                CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
            """)
            db.executemany("INSERT INTO pack_meta VALUES (?,?)",metadata(CODE,NAME,review,production=False).items())
            db.executemany("INSERT INTO place VALUES (?,?,?,?,?,?,?,?,?,?)",[
                (1,NAME,"administrative_boundary","4",None,None,NAME,CODE,27.5,89.5),
                (2,"Example Village","village",None,None,None,NAME,CODE,27.5,89.5)])
            db.execute("INSERT INTO place_geometry VALUES (1,1,'27,89;27,90;28,90;28,89;27,89')")
            db.execute("INSERT INTO place_geometry_rtree VALUES (1,27,28,89,90)")
            db.commit()
            review["databases"][CODE] = summary(snapshot(db))
        return review

    def test_pinned_review_and_haa_reference(self):
        inputs, baseline, review, ref, gap = load_review()
        self.assertEqual(len(review["databases"]),20)
        self.assertEqual(review["settlements"],1193)
        self.assertEqual(ref["properties"]["designation"],DESIGNATION)
        self.assertEqual(ref["properties"]["referenceDistrictCode"],CODE)
        self.assertEqual(ref["properties"]["status"],"reference-only; outside active district lookup")
        self.assertTrue(gap.is_valid)
        self.assertEqual(len([r for r in baseline["outsidePoints"] if r.get("insideNationalGap")]),2)
        self.assertEqual(len(files(review)),22)
        self.assertFalse(any("border" in x for x in files(review)))

    def test_promotion_only_changes_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            source, target = Path(temp)/"source.db", Path(temp)/"target.db"
            review = self.fixture(source)
            before,_= read_db(source,CODE,NAME,review,production=False)
            promote(source,target,CODE,NAME,review)
            after,_=read_db(target,CODE,NAME,review,production=True)
            self.assertEqual(before[1:],after[1:])
            self.assertTrue(REVIEW_KEYS.intersection(dict(before[0])))
            self.assertFalse(REVIEW_KEYS.intersection(dict(after[0])))
            self.assertTrue(PRODUCTION_META.items() <= dict(after[0]).items())
            self.assertEqual(read_db(source,CODE,NAME,review,production=False)[0],before)

    def test_changed_name_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)/"source.db"; review = self.fixture(source)
            with closing(sqlite3.connect(source)) as db:
                db.execute("UPDATE place SET name='Different Village' WHERE id=2")
                db.commit()
            with self.assertRaisesRegex(ValueError,"reviewed v2 logical hash"):
                read_db(source,CODE,NAME,review,production=False)

    def test_overbroad_rtree_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)/"source.db"; review = self.fixture(source)
            with closing(sqlite3.connect(source)) as db:
                db.execute("UPDATE place_geometry_rtree SET min_lat=26 WHERE id=1")
                db.commit()
            with self.assertRaisesRegex(ValueError,"overbroad RTree"):
                read_db(source,CODE,NAME,review,production=False)

    def test_review_db_not_production(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)/"source.db"; review = self.fixture(source)
            with self.assertRaisesRegex(ValueError,"pack metadata"):
                read_db(source,CODE,NAME,review,production=True)

    def test_changed_reference_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            path = directory/"manifest.json"; path.write_text("{}")
            with self.assertRaisesRegex(ValueError,"India manifest changed"):
                refs(path,directory)


if __name__ == "__main__":
    unittest.main()
