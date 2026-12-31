"""Regression tests for review-only corrections, not a live release."""
import json
from pathlib import Path
import sqlite3
import sys
import unittest
from shapely.geometry import box, Point

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts/countries"))
import reconcile_india_border_points as subject


class ReconciliationTest(unittest.TestCase):
    def test_registry_and_decisions_are_complete(self):
        decisions=json.loads((ROOT/"config/india-border-point-decisions.json").read_text())["points"]
        points=json.loads((ROOT/"config/india-reviewed-points.json").read_text())["points"]
        self.assertEqual(len(decisions),32)
        self.assertEqual(len(points),29)
        self.assertEqual({(p["sourcePack"],p["sourceId"]) for p in points},
                         {(p["pack"],p["placeId"]) for p in decisions if p["decision"]!="representative"})
        self.assertEqual(subject.sha256(ROOT/"config/india-border-point-decisions.json"),subject.DECISIONS_SHA)

    def test_representative_changes_only_coordinate(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE place(id,name,place_type,admin_level,sub_district,district,state,state_code,latitude,longitude)")
            db.execute("INSERT INTO place VALUES(1,'Area','administrative_boundary','6',NULL,NULL,'State','IN-GJ',3,3)")
            db.execute("CREATE TABLE place_geometry(id,place_id,geometry)")
            db.execute("INSERT INTO place_geometry VALUES(5,1,'0,0;0,4;4,4;4,0;0,0')")
            db.execute("CREATE TABLE locality_lookup_gate(id,geometry)")
            db.execute("INSERT INTO locality_lookup_gate VALUES(9,'0,0;0,4;4,4;4,0;0,0')")
            old=subject.row(db,1)
            subject.representative(db,1,box(0,0,1,1))
            new=subject.row(db,1)
            self.assertEqual(old[:8],new[:8])
            self.assertTrue(box(0,0,1,1).contains(Point(new[9],new[8])))
            with self.assertRaises(ValueError):
                subject.representative(db,1,box(10,10,11,11))

    def test_ambiguous_existing_hierarchy_is_rejected(self):
        with sqlite3.connect(":memory:") as base, sqlite3.connect(":memory:") as names:
            base.execute("CREATE TABLE place(id,district)")
            base.executemany("INSERT INTO place VALUES(?,?)",[(1,"Kaithal"),(2,"Kaithal")])
            names.execute("CREATE TABLE localized_place_name(place_id,field,name,source_kind)")
            names.executemany("INSERT INTO localized_place_name VALUES(?,?,?,?)",[
                (1,"district","A","generated_transliteration"),(2,"district","B","verified_name")])
            with self.assertRaises(ValueError):
                subject.exact_label(names,base,"Kaithal","district")
            names.execute("UPDATE localized_place_name SET name='A'")
            self.assertEqual(subject.exact_label(names,base,"Kaithal","district"),("A","verified_name"))
