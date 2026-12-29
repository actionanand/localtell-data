#!/usr/bin/env python3
"""Test exact administrative name edits and protection of distinct settlements."""
import unittest
from stage_india_targeted_sadar_aliases import ALIASES,planned_changes,DISPLAY

class SadarAliasesTest(unittest.TestCase):
    def test_exact_scope(self):
        self.assertEqual(len(ALIASES["Allahabad"][3]),35)
        self.assertEqual(len(ALIASES["Faizabad"][3]),28)
        self.assertFalse(ALIASES["Allahabad"][3]&ALIASES["Faizabad"][3])
    def test_city_name_not_renamed(self):
        r={"id":185,"name":"Faizabad","sub_district":"Faizabad","place_type":"city","admin_level":None}
        self.assertEqual(planned_changes(r,5540),{"sub_district":DISPLAY})
        self.assertEqual(r["name"],"Faizabad")
    def test_rename_owner_only(self):
        r={"id":5540,"name":"Faizabad","sub_district":"Faizabad","place_type":"administrative_boundary","admin_level":"6"}
        self.assertEqual(planned_changes(r,5540),{"name":DISPLAY,"sub_district":DISPLAY})
        with self.assertRaises(ValueError):planned_changes(dict(r,place_type="city"),5540)
        with self.assertRaises(ValueError):planned_changes(dict(r,admin_level="5"),5540)
        with self.assertRaises(ValueError):planned_changes(dict(r,name="Other"),5540)

if __name__=="__main__":unittest.main()
