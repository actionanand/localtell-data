import json
from pathlib import Path
import sqlite3
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts/countries"))
from stage_bangladesh_candidate import canonical_sha
from stage_bhutan_followup import EVIDENCE_SHA, apply_actions, expected_row, snapshot, summary

EVIDENCE=json.loads((ROOT/"documentation/reviews/bhutan-followup-evidence.json").read_text(encoding="utf-8"))


def row(item):
    s=item["source"]
    return (item["placeId"],s["displayName"],s["placeType"],None,None,None,
            "District",item["pack"],*s["point"])


def database(rows):
    db=sqlite3.connect(":memory:")
    db.executescript("""
    CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,admin_level TEXT,
      sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
    CREATE TABLE place_geometry(id INTEGER PRIMARY KEY,place_id INTEGER REFERENCES place(id),geometry TEXT);
    CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
    """)
    db.execute("INSERT INTO pack_meta VALUES ('review_only','true')")
    db.executemany("INSERT INTO place VALUES (?,?,?,?,?,?,?,?,?,?)",rows)
    db.commit()
    return db


class BhutanFollowupTest(unittest.TestCase):
    def test_pinned_evidence_and_no_gap_expansion(self):
        self.assertEqual(canonical_sha(EVIDENCE),EVIDENCE_SHA)
        gap=EVIDENCE["nationalGap"]
        self.assertEqual(gap["officialCoveringDistrict"],"Haa")
        self.assertEqual(gap["officialUncoveredKm2"],0)
        self.assertIn("Leave OSM gap outside",gap["resolution"])
        self.assertTrue(EVIDENCE["sengphu"]["officialPointInsideHole"])

    def test_rename_preserves_source_coordinate_and_kind(self):
        item=EVIDENCE["renames"][0]
        old=row(item)
        db=database([old])
        try:
            after=apply_actions(db,snapshot(db),item["pack"],EVIDENCE)
            self.assertEqual(after[1],[(old[0],item["displayName"],*old[2:])])
            self.assertEqual(after[2:],([],[]))
        finally:
            db.close()

    def test_wrong_identity_is_rejected(self):
        item=EVIDENCE["renames"][1]
        old=row(item)
        with self.assertRaisesRegex(ValueError,"source row changed"):
            expected_row([(old[0],"wrong name",*old[2:])],item)

    def test_withholds_only_scoped_rows(self):
        rows=[row(i) for i in EVIDENCE["withheld"]]
        other=(1,"Other","village",None,None,None,"District","BT-44",27.6,91.1)
        db=database([other,*rows])
        try:
            before=snapshot(db)
            after=apply_actions(db,before,"BT-44",EVIDENCE)
            self.assertEqual(after[1],[other])
            self.assertEqual(after[2:],before[2:])
        finally:
            db.close()

    def test_unchanged_pack_logical_hash(self):
        db=database([(1,"Other","village",None,None,None,"District","BT-12",27.6,91.1)])
        try:
            before=snapshot(db)
            after=apply_actions(db,before,"BT-12",EVIDENCE)
            self.assertEqual(summary(before),summary(after))
        finally:
            db.close()


if __name__=="__main__":
    unittest.main()
