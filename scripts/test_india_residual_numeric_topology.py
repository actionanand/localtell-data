#!/usr/bin/env python3
"""Tests for the conservative area bound and targeted LGD reviewer."""
from fractions import Fraction
import unittest
from stage_india_residual_numeric_topology import TARGET,LIMIT,MAX_SCALE,exact_ring_area,equivalent,parts
from review_india_final_residual_hierarchy import admin_key,identity_candidates,code
try:import shapely
except ImportError:shapely=None


class PureTests(unittest.TestCase):
    def test_exact_rational_area(self):
        coords=[(70.,20.),(71.,20.),(70.,21.),(70.,20.)]
        self.assertEqual(exact_ring_area(coords),Fraction(1,2))
        self.assertEqual(exact_ring_area(list(reversed(coords))),Fraction(1,2))
    def test_same_limit_and_scope(self):
        self.assertEqual(LIMIT,Fraction(1,100000000))
        self.assertEqual(MAX_SCALE,12500)
        self.assertEqual({k:len(v) for k,v in TARGET.items()},{"GA":1,"GJ":3})
    def test_name_normalization_and_no_fuzzy_auto_match(self):
        self.assertEqual(admin_key("Manohar Thana Tehsil"),"manoharthana")
        self.assertEqual(code("003938"),"3938")
        r={"id":1,"state_code":"IN-RJ","district":"Jhalawar","name":"Semlihat"}
        ref=[{"district_name":"Jhalawar","village_name":"Semli Hat"},
             {"district_name":"Guna","village_name":"Semlihat"}]
        exact,near=identity_candidates(r,ref)
        self.assertEqual(exact,ref[:1])
        self.assertEqual(near,[])
        r["name"]="Semliha"
        exact,near=identity_candidates(r,ref)
        self.assertFalse(exact)
        self.assertTrue(near)


@unittest.skipUnless(shapely,"Shapely required")
class AreaTests(unittest.TestCase):
    def test_narrow_angular_overlay_passes_without_relaxing_tolerance(self):
        from shapely.geometry import Polygon
        a=Polygon([(70,20),(71,20),(70,21),(70,20)])
        b=Polygon([(70,20),(71,20),(70.5,20.5+1e-13),(70,21),(70,20)])
        self.assertLessEqual(equivalent(a,b)["gain"]["conservativeUpperBoundKm2"],float(LIMIT))
    def test_real_small_change_rejected(self):
        from shapely.geometry import box
        a=box(70,20,71,21);b=box(70,20,71,21+1e-8)
        with self.assertRaises(ValueError):equivalent(a,b)
    def test_bowtie_partition(self):
        ring=[(20,70),(21,71),(20,71),(21,70),(20,70)]
        r,e=parts(ring)
        self.assertEqual(len(r),2)
        self.assertEqual(e["serializedUnionDifference"]["loss"]["conservativeUpperBoundKm2"],0)


if __name__=="__main__":unittest.main()
