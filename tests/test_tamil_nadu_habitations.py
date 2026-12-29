"""Focused regression tests for point-only habitation additions."""
import sqlite3
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from stage_tamil_nadu_habitations import ADDITIONS, contains, correct_osaravilai, distance, lookup, offset


class HabitationLookupTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("""
        CREATE TABLE place (id INTEGER PRIMARY KEY,name TEXT,place_type TEXT,
          admin_level TEXT,sub_district TEXT,district TEXT,state TEXT,state_code TEXT,
          latitude REAL,longitude REAL);
        CREATE TABLE place_geometry (id INTEGER PRIMARY KEY,place_id INTEGER,geometry TEXT);
        CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
        INSERT INTO place VALUES (1,'State','administrative_boundary','4',NULL,NULL,NULL,NULL,8,77);
        INSERT INTO place VALUES (2,'Existing village','village',NULL,NULL,NULL,NULL,NULL,8,77);
        INSERT INTO place_geometry VALUES (1,1,'7.9,76.9;7.9,77.1;8.1,77.1;8.1,76.9;7.9,76.9');
        INSERT INTO place_geometry_rtree VALUES (1,7.9,8.1,76.9,77.1);
        """)
        self.new = offset((8,77),0,400)

    def tearDown(self):
        self.db.close()

    def insert_new(self):
        self.db.execute("INSERT INTO place VALUES (3,'New hamlet','hamlet',NULL,NULL,NULL,NULL,NULL,?,?)",self.new)

    def test_new_point_and_nearby_old_place(self):
        self.assertEqual(lookup(self.db,self.new),(2,"nearest-place"))
        self.insert_new()
        self.assertEqual(lookup(self.db,self.new),(3,"nearest-place"))
        self.assertEqual(lookup(self.db,offset(self.new,0,-100)),(3,"nearest-place"))
        self.assertEqual(lookup(self.db,(8,77)),(2,"nearest-place"))
        self.assertEqual(lookup(self.db,offset((8,77),0,100)),(2,"nearest-place"))
        self.assertEqual(lookup(self.db,(0,0)),(None,None))

    def test_existing_polygon_takes_priority(self):
        self.insert_new()
        self.db.execute("INSERT INTO place_geometry VALUES (2,2,'7.99,76.99;7.99,77.01;8.01,77.01;8.01,76.99;7.99,76.99')")
        self.db.execute("INSERT INTO place_geometry_rtree VALUES (2,7.99,8.01,76.99,77.01)")
        self.assertEqual(lookup(self.db,self.new),(2,"polygon"))

    def test_osaravilai_local_spelling_only(self):
        self.db.execute("CREATE TABLE localized_place_name (place_id INTEGER,field TEXT,name TEXT,source_kind TEXT,PRIMARY KEY(place_id,field))")
        self.db.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)",[
            (21037,"name","ஓசறவிளை","verified_name"),
            (21037,"district","கன்னியாகுமரி","verified_name"),
            (123,"name","ஓசறவிளை","verified_name"),
        ])
        rows={21037:dict(name="Osaravilai",place_type="village",admin_level=None,sub_district="Agastheeswaram",
                         district="Kanniyakumari",state="Tamil Nadu",state_code="IN-TN",
                         latitude=8.0999349,longitude=77.4510371)}
        self.assertEqual(correct_osaravilai(self.db,rows),(21037,"name","ஒசரவிளை","reviewed_transliteration"))
        self.assertEqual(self.db.execute("SELECT * FROM localized_place_name ORDER BY place_id,field").fetchall(),[
            (123,"name","ஓசறவிளை","verified_name"),
            (21037,"district","கன்னியாகுமரி","verified_name"),
            (21037,"name","ஒசரவிளை","reviewed_transliteration")])
        with self.assertRaises(ValueError):
            correct_osaravilai(self.db,rows)

    def test_point_and_names(self):
        self.assertEqual([r[2] for r in ADDITIONS],["சுவாமிவிளை","நைனாபுதூர்"])
        self.assertAlmostEqual(distance((8,77),self.new),400,places=2)
        self.assertTrue(contains([(0,0),(0,1),(1,1),(1,0),(0,0)],(.5,.5)))
        self.assertFalse(contains([(0,0),(0,1),(1,1),(1,0),(0,0)],(2,2)))


if __name__=="__main__":
    unittest.main()
