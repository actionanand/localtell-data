#!/usr/bin/env python3
"""Regression for repeated lookup on overlapping state/settlement rings."""
import sqlite3
import unittest
from contextlib import closing

from stage_uttarakhand_final_names import winning_id


class RepeatedLookupTest(unittest.TestCase):
    def test_overlapping_state_rings_then_nearest_fallback(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("""
                CREATE TABLE place(id INTEGER PRIMARY KEY, name TEXT,
                    place_type TEXT, admin_level TEXT, latitude REAL, longitude REAL);
                CREATE TABLE place_geometry(id INTEGER PRIMARY KEY, place_id INTEGER, geometry TEXT);
                CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
                INSERT INTO place VALUES
                    (1,'State','administrative_boundary','4',1,1),
                    (2,'Other state ring','administrative_boundary','4',1,1),
                    (3,'Village','village',NULL,1,1),
                    (4,'Neighbourhood','neighbourhood',NULL,0.3,0.3),
                    (5,'Larger locality','locality',NULL,0.3,0.3);
                INSERT INTO place_geometry VALUES
                    (1,1,'0,0;0,2;2,2;2,0;0,0'),
                    (2,2,'0,0;0,2;2,2;2,0;0,0'),
                    (4,4,'0.1,0.1;0.1,0.5;0.5,0.5;0.5,0.1;0.1,0.1'),
                    (5,5,'0.1,0.1;0.1,0.6;0.6,0.6;0.6,0.1;0.1,0.1');
                INSERT INTO place_geometry_rtree VALUES
                    (1,0,2,0,2),(2,0,2,0,2),(4,0.1,0.5,0.1,0.5),(5,0.1,0.6,0.1,0.6);
            """)
            # The old helper failed on the second repeated nearest fallback.
            for _ in range(10):
                self.assertEqual(winning_id(db, 1, 1), 3)
                self.assertEqual(winning_id(db, 1, 1), 3)
                self.assertEqual(winning_id(db, 0.3, 0.3), 4)
                self.assertIsNone(winning_id(db, 3, 3))


if __name__ == "__main__":
    unittest.main()
